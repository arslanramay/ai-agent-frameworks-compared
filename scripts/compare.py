"""Measure every implemented framework and write results/<date>/comparison.{json,md}.

Run with `make compare` after `make setup`. Needs uv, Node 24 and npm, and the GitHub CLI (`gh`)
signed in for the project facts. See docs/METHOD.md for what each number means and its limits.

The README's results table sits between two marker comments; this script rewrites it, so the
README always shows the last measured run and never a hand-typed number.
"""

import ast
import datetime as dt
import io
import json
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import tokenize
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRAMEWORKS_DIR = ROOT / "frameworks"
MEASURE_DIR = ROOT / ".measure"
PYTHON_VERSION = os.environ.get("PYTHON_VERSION", "3.13")
IMPORT_RUNS = 7
README_START = "<!-- results:start -->"
README_END = "<!-- results:end -->"

FRAMEWORKS = [
    {"id": "plain_openai", "name": "No framework (OpenAI SDK)", "lang": "Python", "doc": "no-framework", "limit": "`for` loop over `max_steps`",
     "packages": ["openai"], "repo": "openai/openai-python"},
    {"id": "langgraph", "name": "LangGraph", "lang": "Python", "doc": "langgraph", "limit": "`recursion_limit` (graph steps)",
     "packages": ["langgraph", "langchain-openai"], "repo": "langchain-ai/langgraph"},
    {"id": "openai_agents", "name": "OpenAI Agents SDK", "lang": "Python", "doc": "openai-agents-sdk", "limit": "`max_turns`",
     "packages": ["openai-agents"], "repo": "openai/openai-agents-python"},
    {"id": "pydantic_ai", "name": "Pydantic AI", "lang": "Python", "doc": "pydantic-ai", "limit": "`UsageLimits(request_limit=...)`",
     "packages": ["pydantic-ai-slim"], "repo": "pydantic/pydantic-ai"},
    {"id": "crewai", "name": "CrewAI", "lang": "Python", "doc": "crewai", "limit": "`Agent(max_iter=...)`",
     "packages": ["crewai"], "repo": "crewAIInc/crewAI"},
    {"id": "google_adk", "name": "Google ADK", "lang": "Python", "doc": "google-adk", "limit": "`RunConfig(max_llm_calls=...)`",
     "packages": ["google-adk", "litellm"], "repo": "google/adk-python"},
    {"id": "typescript_ai_sdk", "name": "Vercel AI SDK", "lang": "TypeScript", "doc": "vercel-ai-sdk", "limit": "`stopWhen: isStepCount(...)`",
     "packages": ["ai", "@ai-sdk/openai-compatible"], "repo": "vercel/ai"},
    {"id": "typescript_mastra", "name": "Mastra", "lang": "TypeScript", "doc": "mastra", "limit": "`maxSteps`",
     "packages": ["@mastra/core"], "repo": "mastra-ai/mastra"},
]


def sh(*args: str, cwd: Path = ROOT, check: bool = True) -> str:
    """Run a command and return its stdout."""
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise RuntimeError(f"{' '.join(args)} failed:\n{result.stdout}\n{result.stderr}")
    return result.stdout


def largest_entries(path: Path, count: int = 3) -> list[dict]:
    """The biggest top-level entries in site-packages or node_modules (scoped npm packages counted per package)."""
    entries = []
    for child in path.iterdir():
        if child.name.startswith(".") or child.name.endswith((".dist-info", ".pth")):
            continue
        children = list(child.iterdir()) if child.name.startswith("@") and child.is_dir() else [child]
        entries += [(c.relative_to(path).as_posix(), apparent_size(c) if c.is_dir() else c.stat().st_size) for c in children]
    entries.sort(key=lambda e: -e[1])
    return [{"name": name, "bytes": size} for name, size in entries[:count]]


def apparent_size(path: Path) -> int:
    # Sum of file sizes, not disk blocks: uv and npm may hard-link or clone files, which makes du misleading.
    total = 0
    for dirpath, _, filenames in os.walk(path):
        for name in filenames:
            file = Path(dirpath) / name
            if not file.is_symlink():
                total += file.stat().st_size
    return total


# ---------------------------------------------------------------- lines of code

def python_loc(path: Path) -> int:
    """Count lines that hold code: not blank, not comment-only, not inside a docstring."""
    source = path.read_text(encoding="utf-8")
    docstring_lines: set[int] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                docstring_lines.update(range(first.lineno, first.end_lineno + 1))
    code_lines: set[int] = set()
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type not in (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT,
                              tokenize.DEDENT, tokenize.ENDMARKER):
            code_lines.update(range(token.start[0], token.end[0] + 1))
    return len(code_lines - docstring_lines)


def typescript_loc(path: Path) -> int:
    """Count lines that hold code: not blank, not a // comment line, not inside a /* */ block."""
    count, in_block = 0, False
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if in_block:
            in_block = "*/" not in stripped
            continue
        if stripped.startswith("/*"):
            in_block = "*/" not in stripped
            continue
        if stripped and not stripped.startswith("//"):
            count += 1
    return count


# ---------------------------------------------------------------- install footprint

def measure_python_install(fw: dict) -> dict:
    venv = MEASURE_DIR / fw["id"]
    shutil.rmtree(venv, ignore_errors=True)
    sh("uv", "venv", "--quiet", "-p", PYTHON_VERSION, str(venv))
    sh("uv", "pip", "install", "--quiet", "-p", str(venv), "-r", str(FRAMEWORKS_DIR / fw["id"] / "requirements.txt"))
    installed = json.loads(sh("uv", "pip", "list", "--format", "json", "-p", str(venv)))
    site_packages = next(venv.glob("lib/python*/site-packages"))
    versions = {p["name"].lower(): p["version"] for p in installed}
    return {
        "installed_packages": len(installed),
        "install_bytes": apparent_size(site_packages),
        "largest": largest_entries(site_packages),
        "versions": {name: versions.get(name.lower()) for name in fw["packages"]},
    }


def measure_node_install(fw: dict) -> dict:
    target = MEASURE_DIR / fw["id"]
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    for name in ("package.json", "package-lock.json"):
        shutil.copy(FRAMEWORKS_DIR / fw["id"] / name, target / name)
    sh("npm", "ci", "--no-audit", "--no-fund", "--loglevel=error", cwd=target)
    paths = {line for line in sh("npm", "ls", "--all", "--parseable", cwd=target).splitlines() if line.strip()}
    lock = json.loads((target / "package-lock.json").read_text())
    return {
        # npm ls lists the project itself first; it is not a dependency.
        "installed_packages": len(paths - {str(target), str(target.resolve())}),
        "install_bytes": apparent_size(target / "node_modules"),
        "largest": largest_entries(target / "node_modules"),
        "versions": {name: lock["packages"].get(f"node_modules/{name}", {}).get("version") for name in fw["packages"]},
    }


# ---------------------------------------------------------------- import time

def import_seconds(fw: dict) -> float:
    folder = FRAMEWORKS_DIR / fw["id"]
    if fw["lang"] == "Python":
        cmd = [str(folder / ".venv" / "bin" / "python"), "-c",
               "import time; t = time.perf_counter(); import agent; print(time.perf_counter() - t)"]
    else:
        cmd = ["node", "--input-type=module", "-e",
               "const t = performance.now(); await import('./agent.ts'); console.log((performance.now() - t) / 1000)"]
    # The first run writes bytecode caches; it is thrown away so every counted run starts from the same state.
    samples = []
    for _ in range(IMPORT_RUNS + 1):
        out = subprocess.run(cmd, cwd=folder, capture_output=True, text=True, check=True).stdout
        samples.append(float(out.strip().splitlines()[-1]))
    return statistics.median(samples[1:])


# ---------------------------------------------------------------- tests and wire behaviour

def run_tests(fw: dict) -> dict:
    folder = FRAMEWORKS_DIR / fw["id"]
    if fw["lang"] == "Python":
        out = sh(str(folder / ".venv" / "bin" / "python"), "-m", "pytest", "-q", "-p", "no:warnings",
                 "-p", "no:cacheprovider", "test_agent.py", cwd=folder, check=False)
        passed = int(m.group(1)) if (m := re.search(r"(\d+) passed", out)) else 0
        failed = int(m.group(1)) if (m := re.search(r"(\d+) failed", out)) else 0
    else:
        out = sh("node", "--test", "agent.test.ts", cwd=folder, check=False)
        passed = int(m.group(1)) if (m := re.search(r"ℹ pass (\d+)", out)) else 0
        failed = int(m.group(1)) if (m := re.search(r"ℹ fail (\d+)", out)) else 0
    return {"passed": passed, "failed": failed}


def probe(fw: dict) -> dict:
    folder = FRAMEWORKS_DIR / fw["id"]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "probe.json"
        if fw["lang"] == "Python":
            sh(str(folder / ".venv" / "bin" / "python"), str(ROOT / "scripts" / "probe.py"), str(out), cwd=folder)
        else:
            sh("node", str(ROOT / "scripts" / "probe.ts"), str(folder), str(out))
        data = json.loads(out.read_text())
    per_case = data["requests"]
    return {
        "model_calls": sum(len(reqs) for reqs in per_case.values()),
        "structured_output": classify_structured_output(per_case),
        "blocked_network": data["blocked"],
        "step_limit": data["step_limit"],
    }


def classify_structured_output(per_case: dict[str, list[dict]]) -> str:
    """Describe how the framework asked the model for the final structured answer."""
    requests = [r for reqs in per_case.values() for r in reqs]
    domain = {"calculator", "search_docs"}
    output_tool = any(
        t.get("function", {}).get("name") not in domain and '"answer"' in json.dumps(t.get("function", {}).get("parameters", {}))
        for r in requests for t in r.get("tools") or []
    )
    response_format = any(r.get("response_format") for r in requests)
    final_without_tools = all(reqs and not reqs[-1].get("tools") for reqs in per_case.values())
    schema_in_prompt = any(
        '"sources"' in (m["content"] if isinstance(m.get("content"), str) else json.dumps(m.get("content")))
        for r in requests for m in r.get("messages", [])
        if m.get("role") in ("system", "user")
    )
    if output_tool and not response_format:
        return "output tool call"
    if response_format and final_without_tools:
        return "extra call with JSON schema"
    if response_format:
        return "JSON schema (response_format)"
    if schema_in_prompt:
        return "schema in prompt, JSON parsed from text"
    return "unknown"


# ---------------------------------------------------------------- project facts

def github_facts(repo: str) -> dict:
    info = json.loads(sh("gh", "api", f"repos/{repo}"))
    release = json.loads(sh("gh", "api", f"repos/{repo}/releases/latest", check=False) or "{}")
    return {
        "full_name": info["full_name"],
        "stars": info["stargazers_count"],
        "github_license": (info.get("license") or {}).get("spdx_id"),
        "pushed_at": info["pushed_at"][:10],
        "latest_release": release.get("tag_name"),
        "latest_release_date": (release.get("published_at") or "")[:10] or None,
    }


def package_facts(fw: dict, version: str) -> dict:
    """Licence declared by the main package and the date the tested version was published."""
    name = fw["packages"][0]
    if fw["lang"] == "Python":
        with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version}/json", timeout=30) as response:
            data = json.loads(response.read())
        info = data["info"]
        license_ = info.get("license_expression") or info.get("license") or ""
        if not license_ or len(license_) > 40:
            classifiers = [c.rsplit(" :: ", 1)[-1] for c in info.get("classifiers", []) if c.startswith("License ::")]
            license_ = classifiers[0] if classifiers else license_[:40]
        published = min(u["upload_time_iso_8601"] for u in data["urls"])[:10] if data["urls"] else None
        license_ = license_ or "not declared"
    else:
        meta = json.loads(sh("npm", "view", f"{name}@{version}", "license", "time", "--json"))
        license_, published = meta.get("license"), meta.get("time", {}).get(version, "")[:10] or None
    return {"package_license": license_, "version_published": published}


# ---------------------------------------------------------------- output

def human_bytes(n: int) -> str:
    return f"{n / 1_000_000:.0f} MB" if n >= 10_000_000 else f"{n / 1_000_000:.1f} MB"


def render_markdown(report: dict) -> str:
    env = report["environment"]
    lines = [
        f"Measured on {report['date']} with Python {env['python']} and Node {env['node']} "
        f"on {env['os']} ({env['machine']}). Produced by [scripts/compare.py](scripts/compare.py); "
        f"raw data in [results/{report['date']}/comparison.json](results/{report['date']}/comparison.json). "
        "How each number is taken: [docs/METHOD.md](docs/METHOD.md).",
        "",
        "| Framework | Version tested | Test suite | Model calls for 5 questions | Final answer requested as | "
        "Lines of code | Installed packages | Install size | Cold import |",
        "|---|---|---|---|---|---:|---:|---:|---:|",
    ]
    for r in report["frameworks"]:
        version = ", ".join(f"{k} {v}" for k, v in r["versions"].items())
        lines.append(
            f"| [{r['name']}](docs/{r['doc']}.md) ({r['lang']}) | {version} | "
            f"{r['tests']['passed']} passed, {r['tests']['failed']} failed | {r['model_calls']} | {r['structured_output']} | "
            f"{r['loc']} | {r['installed_packages']} | {human_bytes(r['install_bytes'])} | {r['import_seconds']:.2f} s |"
        )
    lines += [
        "",
        "Step limit: the GPU question needs three model calls. With `AGENT_MAX_STEPS=2` each implementation ends like this:",
        "",
        "| Framework | Limit setting used | Outcome | Model calls made |",
        "|---|---|---|---:|",
    ]
    for r in report["frameworks"]:
        lines.append(f"| {r['name']} | {r['limit_setting']} | {r['step_limit']['outcome']} | {r['step_limit']['model_calls']} |")
    lines += [
        "",
        f"Project facts from the GitHub API and the package registries, read on {report['date']}:",
        "",
        "| Framework | Repository | Stars | Licence (GitHub / package) | Last push | Latest GitHub release | Tested version published |",
        "|---|---|---:|---|---|---|---|",
    ]
    for r in report["frameworks"]:
        g = r["github"]
        lines.append(
            f"| {r['name']} | [{g['full_name']}](https://github.com/{g['full_name']}) | {g['stars']:,} | "
            f"{g['github_license']} / {r['package_license']} | {g['pushed_at']} | "
            f"`{g['latest_release']}` ({g['latest_release_date']}) | {r['version_published']} |"
        )
    return "\n".join(lines) + "\n"


def update_readme(table: str) -> None:
    readme = ROOT / "README.md"
    if not readme.exists():
        return
    text = readme.read_text(encoding="utf-8")
    if README_START not in text or README_END not in text:
        return
    head, rest = text.split(README_START, 1)
    _, tail = rest.split(README_END, 1)
    readme.write_text(f"{head}{README_START}\n{table}{README_END}{tail}", encoding="utf-8")


def main() -> None:
    only = set(sys.argv[1:])
    date = dt.date.today().isoformat()
    python_bin = FRAMEWORKS_DIR / "plain_openai" / ".venv" / "bin" / "python"
    report = {
        "date": date,
        "environment": {
            "python": sh(str(python_bin), "-c", "import platform; print(platform.python_version())").strip(),
            "node": sh("node", "--version").strip().lstrip("v"),
            "os": f"macOS {platform.mac_ver()[0]}" if platform.system() == "Darwin" else platform.platform(),
            "machine": platform.machine(),
            "cpu": sh("sysctl", "-n", "machdep.cpu.brand_string", check=False).strip() if platform.system() == "Darwin" else platform.processor(),
            "import_runs": IMPORT_RUNS,
        },
        "frameworks": [],
    }
    for fw in FRAMEWORKS:
        if only and fw["id"] not in only:
            continue
        print(f"measuring {fw['name']}...", flush=True)
        folder = FRAMEWORKS_DIR / fw["id"]
        install = measure_python_install(fw) if fw["lang"] == "Python" else measure_node_install(fw)
        source = folder / ("agent.py" if fw["lang"] == "Python" else "agent.ts")
        record = {
            "id": fw["id"],
            "name": fw["name"],
            "lang": fw["lang"],
            "doc": fw["doc"],
            "limit_setting": fw["limit"],
            **install,
            "loc": python_loc(source) if fw["lang"] == "Python" else typescript_loc(source),
            "import_seconds": round(import_seconds(fw), 3),
            "tests": run_tests(fw),
            **probe(fw),
            "github": github_facts(fw["repo"]),
            **package_facts(fw, install["versions"][fw["packages"][0]]),
        }
        report["frameworks"].append(record)

    out_dir = ROOT / "results" / date
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "comparison.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    table = render_markdown(report)
    # The table's relative links are written for the README at the repository root; repoint them for this folder.
    dated_table = re.sub(r"\]\((?!https?://)", "](../../", table)
    (out_dir / "comparison.md").write_text(f"# Comparison, {date}\n\n{dated_table}", encoding="utf-8")
    if not only:
        update_readme(table)
    print(table)


if __name__ == "__main__":
    main()
