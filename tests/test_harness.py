"""The shared checks must fail on wrong results, or every framework test passing means nothing."""

import pytest

from research_task import ResearchResult, Step
from research_task.golden import GOLDEN
from research_task.testing import check_advertised_tools, check_result

GPU = next(case for case in GOLDEN if case.id == "lookup_then_calculate")
GOOD = ResearchResult(
    answer="At $1.84 an hour, one on-demand GPU node running for 30 days costs $1324.8.",
    sources=["gpu-costs.md"],
    steps=[
        Step("search_docs", {"query": "GPU node on-demand cost per hour"}, "source: gpu-costs.md"),
        Step("calculator", {"expression": "1.84 * 24 * 30"}, "1324.8"),
    ],
)


def test_good_result_passes():
    check_result(GOOD, GPU)


@pytest.mark.parametrize(
    "broken",
    [
        ResearchResult(answer="It costs about $1300.", sources=GOOD.sources, steps=GOOD.steps),
        ResearchResult(answer=GOOD.answer, sources=[], steps=GOOD.steps),
        ResearchResult(answer=GOOD.answer, sources=GOOD.sources, steps=GOOD.steps[:1]),
        ResearchResult(answer=GOOD.answer, sources=GOOD.sources, steps=[GOOD.steps[0], Step("calculator", {"expression": "1.84 * 24 * 30"}, "0")]),
        ResearchResult(answer=GOOD.answer, sources=GOOD.sources, steps=[GOOD.steps[0], Step("calculator", {"expr": "1.84 * 24 * 30"}, "1324.8")]),
    ],
    ids=["answer", "sources", "missing_step", "tool_output", "argument_name"],
)
def test_wrong_result_fails(broken):
    with pytest.raises(AssertionError):
        check_result(broken, GPU)


def test_missing_tool_schema_fails():
    requests = [{"tools": [{"function": {"name": "calculator", "parameters": {
        "properties": {"expression": {}}, "required": ["expression"]}}}]}]
    with pytest.raises(AssertionError, match="search_docs"):
        check_advertised_tools(requests)
