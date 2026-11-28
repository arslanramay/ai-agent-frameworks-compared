"""The task every framework implements: two tools, a small corpus, golden questions and a fake LLM."""

from research_task.config import Settings, load_instructions, settings
from research_task.result import ResearchResult, Step
from research_task.tools import calculator, search_docs

__all__ = [
    "ResearchResult",
    "Settings",
    "Step",
    "calculator",
    "load_instructions",
    "search_docs",
    "settings",
]
