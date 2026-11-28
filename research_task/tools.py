"""The two tools. Plain functions with no framework imports; each implementation wraps them its own way."""

import ast
import operator
import re
from functools import cache
from pathlib import Path

CORPUS_DIR = Path(__file__).parent / "corpus"
MAX_HITS = 2
MAX_EXPRESSION_LENGTH = 200

_BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _evaluate(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _evaluate(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
        left, right = _evaluate(node.left), _evaluate(node.right)
        # A model can ask for 9**9**9; cap exponents so one tool call cannot hang the process.
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("exponent too large")
        return _BINARY[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_evaluate(node.operand))
    raise ValueError(f"unsupported syntax: {type(node).__name__}")


def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression such as '1.84 * 24 * 30'. Supports + - * / % ** and parentheses."""
    # Never eval() model output. Walking the AST allows numbers and operators and nothing else.
    if len(expression) > MAX_EXPRESSION_LENGTH:
        return "error: expression too long"
    try:
        value = _evaluate(ast.parse(expression.replace(",", ""), mode="eval"))
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError) as exc:
        # Returned, not raised: the model reads the message and can correct its expression.
        return f"error: {exc}"
    # Round off float noise (2340 * 0.175 is 409.49999999999994 in binary floating point).
    rounded = round(float(value), 10)
    return str(int(rounded)) if rounded.is_integer() else repr(rounded)


_STOPWORDS = frozenset(
    "a an and are as at be by do does for from how in is it of on or per the to we what when which who why with".split()
)


def _stem(word: str) -> str:
    # Crude suffix stripping so "retry", "retries" and "retried" match. Enough for a small English corpus.
    if len(word) > 4:
        for suffix, replacement in (("ies", "y"), ("ied", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
            if word.endswith(suffix):
                return word[: -len(suffix)] + replacement
    return word


def _terms(text: str) -> list[str]:
    return [_stem(t) for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOPWORDS]


@cache
def _load_corpus() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    notes = []
    for path in sorted(CORPUS_DIR.glob("*.md")):
        lines = path.read_text(encoding="utf-8").strip().splitlines()
        title = lines[0].lstrip("# ").strip()
        blocks = (p.strip() for p in "\n".join(lines[1:]).split("\n\n"))
        paragraphs = tuple(p for p in blocks if p and not p.startswith("#"))
        notes.append((path.name, title, paragraphs))
    return tuple(notes)


def search_docs(query: str) -> str:
    """Search the team's notes by keyword. Returns the best matching notes with their file names and excerpts."""
    query_terms = set(_terms(query))
    hits = []
    for name, title, paragraphs in _load_corpus():
        title_terms = set(_terms(title))
        para_scores = [len(query_terms & set(_terms(p))) for p in paragraphs]
        # Title matches count triple: a note titled "Log retention" should beat one that mentions retention once.
        score = 3 * len(query_terms & title_terms) + sum(para_scores)
        if score:
            best = sorted(range(len(paragraphs)), key=lambda i: -para_scores[i])[:2]
            excerpt = " ".join(paragraphs[i] for i in sorted(best))
            hits.append((score, name, title, excerpt))
    if not hits:
        return "No matching notes."
    hits.sort(key=lambda h: (-h[0], h[1]))
    # Drop weak matches that share one common word with the query; they only add noise to the context.
    cutoff = hits[0][0] / 2
    return "\n\n".join(
        f"source: {name}\ntitle: {title}\nexcerpt: {' '.join(excerpt.split())}"
        for score, name, title, excerpt in hits[:MAX_HITS]
        if score >= cutoff
    )
