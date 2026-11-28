import importlib

import pytest

from research_task.testing import GOLDEN, check_advertised_tools, check_result, fake_llm_env


@pytest.fixture(scope="module")
def fake_llm():
    # Import the agent inside the network guard so calls made at import time are caught too.
    with fake_llm_env() as server:
        server.agent = importlib.import_module("agent")
        yield server


@pytest.mark.parametrize("case", GOLDEN, ids=lambda case: case.id)
def test_golden_question(case, fake_llm):
    check_result(fake_llm.agent.run(case.question), case)


def test_tools_offered_with_correct_schemas(fake_llm):
    fake_llm.requests.clear()
    fake_llm.agent.run(GOLDEN[0].question)
    check_advertised_tools(fake_llm.requests)


def test_no_network_beyond_localhost(fake_llm):
    assert fake_llm.blocked == [], f"blocked network attempts: {fake_llm.blocked}"
