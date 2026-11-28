"""The common return type, so one test harness can check every framework."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Step:
    tool: str
    args: dict[str, Any]
    output: str


@dataclass(frozen=True)
class ResearchResult:
    answer: str
    sources: list[str]
    # Built from the framework's own record of the run, not from the model's claims about what it did.
    steps: list[Step] = field(default_factory=list)
