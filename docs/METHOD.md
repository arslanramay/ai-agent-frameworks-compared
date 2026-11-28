# Method

How every number in the results table is produced, and what it cannot tell you. All of it comes from [scripts/compare.py](../scripts/compare.py), run with `make compare`. The script writes `results/<date>/comparison.json` (raw data) and `comparison.md`, and rewrites the table in the [README](../README.md) between two marker comments, so the README never carries a hand-typed number.

## Contents

- [Ground rules](#ground-rules)
- [Measurements](#measurements)
- [Project facts](#project-facts)
- [The offline guard](#the-offline-guard)
- [Fairness choices](#fairness-choices)
- [Limits](#limits)
- [Reproducing a run](#reproducing-a-run)

## Ground rules

- One task, one set of tools, one prompt ([research_task/instructions.md](../research_task/instructions.md)) and one set of golden questions for every framework.
- Each implementation uses its framework's own way of declaring tools, asking for structured output and limiting steps. Nothing is bent to make frameworks look alike.
- The `steps` field of each result is read from the framework's own record of the run (messages, run items or events), so the tests check what the framework did, not what the model said it did.
- Each Python framework has its own virtualenv. Their pins clash: CrewAI 1.15.45 requires `openai<3`, while the others installed `openai` 3.60.0.
- Versions are pinned in each folder's `requirements.txt` or `package-lock.json`. The newest stable release of each framework that installed was used, as of the run date.

## Measurements

| Column | How it is measured | Rule |
|---|---|---|
| Version tested | The installed version of the main packages in the measurement environment | Read from `uv pip list` or `package-lock.json` |
| Test suite | Runs the framework's test file and parses the pass and fail counts | Every test in the file, not only the five golden questions |
| Model calls for 5 questions | Runs each golden question once against the fake server and counts the chat completion requests it received | Includes any extra call a framework makes for the final answer |
| Final answer requested as | Inspects those requests | See [classification](#how-the-final-answer-is-classified) below |
| Lines of code | Counts lines in `agent.py` or `agent.ts` only | A line counts if it holds code. Blank lines, comment-only lines and docstrings are left out. For TypeScript, `//` lines and `/* */` blocks are left out. Shared tools, prompts, tests and the TypeScript tools port are excluded for everyone. |
| Installed packages | Creates an empty environment in `.measure/<framework>`, installs only the runtime requirements (no test tools, no shared package), and counts the distributions | Python: `uv pip list`. TypeScript: unique paths from `npm ls --all --parseable` after `npm ci`, minus the project itself |
| Install size | Sum of the sizes of all files in `site-packages` or `node_modules` of that fresh environment | Apparent file size, not disk blocks: uv and npm can hard-link or clone files from a cache, which makes `du` misleading. Symlinks are skipped. Reported in decimal megabytes. |
| Cold import | Starts a fresh process that times `import agent` (Python, with `time.perf_counter`) or `await import('./agent.ts')` (Node, with `performance.now`) | One warm-up run is discarded so that bytecode caches exist; the median of the next seven runs is reported. Interpreter start-up time is not included. |
| Step limit | Runs the GPU question, which needs three model calls, with `AGENT_MAX_STEPS=2` | Records whether the implementation raised, and what, or returned an answer, plus the number of model calls made |

### How the final answer is classified

| Label | Meaning on the wire |
|---|---|
| JSON schema (response_format) | Requests carry `response_format` with the schema, together with the tools |
| extra call with JSON schema | The tool loop ends, then a separate request without tools asks for the schema |
| output tool call | The framework offers an extra tool whose arguments are the answer schema, and the model "calls" it to finish |
| schema in prompt, JSON parsed from text | No `response_format`; the schema text is in the prompt and the reply is parsed |

## Project facts

| Column | Source |
|---|---|
| Stars, last push | `gh api repos/OWNER/NAME`, read on the run date |
| Licence (GitHub / package) | GitHub's licence detection from the same call, then the licence the package itself declares: PyPI's `license_expression`, `license` or licence classifier, or the npm `license` field. GitHub reports `NOASSERTION` when it cannot match the file to one licence, as with the Apache-2.0 text of the Vercel AI SDK and Mastra's mixed licence. "not declared" means the package metadata has no licence field. |
| Latest GitHub release | `gh api repos/OWNER/NAME/releases/latest`, shown as the tag. In monorepos (LangGraph, Vercel AI SDK, Mastra) this can be a different package from the one tested, such as `cli==...`. |
| Tested version published | The upload date of the tested version on PyPI, or its publish time on npm |

## The offline guard

The tests promise no network beyond the fake server. Two guards check this, and both have blind spots.

| Side | How it works | What it cannot see |
|---|---|---|
| Python ([research_task/testing.py](../research_task/testing.py)) | Replaces `socket.getaddrinfo` and `socket.socket.connect` while the tests run. Any lookup or connection to a host other than this machine is refused and recorded; a test asserts the record is empty. The agent module is imported inside the guard, so import-time calls count. | Network calls made by native extensions that open their own sockets |
| TypeScript ([research_task/testing.ts](../research_task/testing.ts)) | Wraps `globalThis.fetch` and records every URL; a test asserts all of them point at the fake server | Calls made with `node:http`, `node:https` or other clients |

The Python blind spot is real, not theoretical. LiteLLM, which Google ADK uses for non-Gemini models, downloads its model price list from GitHub when it is imported, through a native fetcher that the socket guard never saw. The ADK implementation sets `LITELLM_LOCAL_MODEL_COST_MAP=True` to use the bundled copy, and its test checks LiteLLM's own record of where the list came from.

## Fairness choices

- **LangGraph's extra model call.** The LangGraph version builds the graph by hand and asks for the final answer in a separate `respond` node. That costs one extra call per question. The prebuilt `create_react_agent` also takes a `response_format`, but it is deprecated in LangGraph 1.x in favour of `create_agent` in the separate `langchain` package, so this implementation builds the graph itself with LangGraph's own pieces.
- **Telemetry switches count as code.** CrewAI's implementation sets three environment variables before import and ADK's sets one. They are part of using those frameworks offline, so they are counted in lines of code.
- **TypeScript tools are a port.** [research_task/tools.ts](../research_task/tools.ts) reimplements the two tools. A test in each TypeScript suite runs both versions on the same inputs and requires identical output.
- **Tool descriptions and prompts are identical** across implementations, apart from CrewAI, whose agent also needs a role, goal and backstory. The shared instructions are passed as the backstory.

## Limits

- **No model quality, latency or cost.** The fake server is scripted. It proves wiring, not intelligence.
- **One machine, one run.** Import times are medians on one machine (recorded in the JSON as CPU, OS and runtime versions). They vary between runs and machines; compare them with each other, not with numbers from elsewhere.
- **Install size depends on the platform.** Wheels differ by operating system and CPU, so sizes on Linux x86-64 will not match.
- **Small task.** Lines of code for one agent with two tools say little about a large system. The interesting differences at that scale (persistence, multi-agent coordination, deployment) are not measured here.
- **The fake server speaks Chat Completions only.** Frameworks that default to another API (the OpenAI Agents SDK defaults to the Responses API) are configured to use Chat Completions.
- **Stars and dates change daily.** They are a snapshot from the run date.

## Reproducing a run

```bash
make setup
make compare   # needs uv, Node 24, npm, network access for installs, and gh signed in
```

The script reinstalls each framework into `.measure/` (ignored by git), so the first run downloads packages. Pass framework folder names to measure a subset without touching the README: `frameworks/plain_openai/.venv/bin/python scripts/compare.py langgraph crewai`.
