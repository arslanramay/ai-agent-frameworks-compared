"""The five golden questions, the tool calls each one should take, and what a correct result contains.

The fake LLM server plays these scripts. The test harness checks results against the same data,
so a question, its script and its expectations live in one place.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolStep:
    tool: str
    args: dict[str, Any]


@dataclass(frozen=True)
class GoldenCase:
    id: str
    question: str
    steps: tuple[ToolStep, ...]
    # Filled with the real tool outputs as {step0}, {step1}..., so a wrong tool result shows up in the answer.
    answer_template: str
    expected_sources: tuple[str, ...]
    answer_must_contain: tuple[str, ...] = field(default=())
    expected_outputs: dict[int, str] = field(default_factory=dict)


GOLDEN: tuple[GoldenCase, ...] = (
    GoldenCase(
        id="lookup",
        question="How many times does the ingestion service retry a failed batch before it goes to the dead-letter queue?",
        steps=(ToolStep("search_docs", {"query": "ingestion retry failed batch dead-letter queue"}),),
        answer_template=(
            "A failed batch is retried 5 times with exponential backoff, then moved to the dead-letter queue."
        ),
        expected_sources=("ingestion-service.md",),
        answer_must_contain=("5 times",),
    ),
    GoldenCase(
        id="arithmetic",
        question="What is 17.5% of 2,340?",
        steps=(ToolStep("calculator", {"expression": "2340 * 0.175"}),),
        answer_template="17.5% of 2,340 is {step0}.",
        expected_sources=(),
        answer_must_contain=("409.5",),
        expected_outputs={0: "409.5"},
    ),
    GoldenCase(
        id="lookup_then_calculate",
        question="What would one on-demand GPU node cost for 30 days running around the clock?",
        steps=(
            ToolStep("search_docs", {"query": "GPU node on-demand cost per hour"}),
            ToolStep("calculator", {"expression": "1.84 * 24 * 30"}),
        ),
        answer_template="At $1.84 an hour, one on-demand GPU node running for 30 days costs ${step1}.",
        expected_sources=("gpu-costs.md",),
        answer_must_contain=("1324.8",),
        expected_outputs={1: "1324.8"},
    ),
    GoldenCase(
        id="compare_two_notes",
        question="Which do we keep longer, archived logs or downsampled metrics?",
        steps=(
            ToolStep("search_docs", {"query": "log retention"}),
            ToolStep("search_docs", {"query": "metrics retention downsampled"}),
        ),
        answer_template="Downsampled metrics are kept longer: 400 days, against 365 days for archived logs.",
        expected_sources=("log-retention.md", "metrics-retention.md"),
        answer_must_contain=("400 days",),
    ),
    GoldenCase(
        id="not_in_notes",
        question="Who is on call for the billing team this week?",
        steps=(ToolStep("search_docs", {"query": "billing on-call rotation"}),),
        answer_template="The notes do not say who is on call for the billing team.",
        expected_sources=(),
        answer_must_contain=("do not say",),
        expected_outputs={0: "No matching notes."},
    ),
)


def find_case(text: str) -> GoldenCase | None:
    """Return the golden case whose question appears in the text, ignoring whitespace differences."""
    flat = " ".join(text.split())
    for case in GOLDEN:
        if case.question in flat:
            return case
    return None


if __name__ == "__main__":
    # The TypeScript tests read the golden cases from here, so the cases are defined once.
    import dataclasses
    import json

    print(json.dumps([dataclasses.asdict(case) for case in GOLDEN], indent=2))
