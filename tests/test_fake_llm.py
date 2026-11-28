"""The fake server is test infrastructure, so it gets tests of its own."""

import json
import urllib.request

import pytest

from research_task.fake_llm import UNKNOWN_QUESTION_REPLY, running_server
from research_task.golden import GOLDEN

TOOLS = [
    {"type": "function", "function": {"name": "calculator", "parameters": {"type": "object"}}},
    {"type": "function", "function": {"name": "search_docs", "parameters": {"type": "object"}}},
]
GPU = next(case for case in GOLDEN if case.id == "lookup_then_calculate")


@pytest.fixture(scope="module")
def base_url():
    with running_server() as server:
        yield server.base_url


def post(base_url, body):
    request = urllib.request.Request(
        f"{base_url}/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request) as response:
        return json.loads(response.read())["choices"][0]


def tool_turn(call_id, name, args, output):
    return [
        {"role": "assistant", "content": None, "tool_calls": [
            {"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
        ]},
        {"role": "tool", "tool_call_id": call_id, "content": output},
    ]


def test_first_turn_is_the_first_scripted_tool_call(base_url):
    choice = post(base_url, {"messages": [{"role": "user", "content": GPU.question}], "tools": TOOLS})
    assert choice["finish_reason"] == "tool_calls"
    call = choice["message"]["tool_calls"][0]["function"]
    assert (call["name"], json.loads(call["arguments"])) == ("search_docs", GPU.steps[0].args)


def test_final_answer_uses_real_tool_outputs(base_url):
    messages = [{"role": "user", "content": GPU.question}]
    messages += tool_turn("a", "search_docs", GPU.steps[0].args, "source: gpu-costs.md\ntitle: GPU node costs")
    messages += tool_turn("b", "calculator", GPU.steps[1].args, "999.9")
    choice = post(base_url, {"messages": messages, "tools": TOOLS})
    assert choice["finish_reason"] == "stop"
    # The answer carries whatever the tool returned, so a broken tool shows up in the answer.
    assert json.loads(choice["message"]["content"]) == {
        "answer": "At $1.84 an hour, one on-demand GPU node running for 30 days costs $999.9.",
        "sources": ["gpu-costs.md"],
    }


def test_final_answer_goes_through_an_offered_output_tool(base_url):
    case = next(c for c in GOLDEN if c.id == "arithmetic")
    messages = [{"role": "user", "content": case.question}, *tool_turn("a", "calculator", case.steps[0].args, "409.5")]
    output_tool = {"type": "function", "function": {"name": "final_result", "parameters": {
        "type": "object", "properties": {"answer": {"type": "string"}, "sources": {"type": "array"}}}}}
    choice = post(base_url, {"messages": messages, "tools": [*TOOLS, output_tool]})
    call = choice["message"]["tool_calls"][0]["function"]
    assert call["name"] == "final_result"
    assert json.loads(call["arguments"]) == {"answer": "17.5% of 2,340 is 409.5.", "sources": []}


def test_json_wrapped_tool_output_is_unwrapped(base_url):
    case = next(c for c in GOLDEN if c.id == "lookup")
    output = json.dumps({"result": "source: ingestion-service.md\ntitle: Ingestion service"})
    messages = [{"role": "user", "content": case.question}, *tool_turn("a", "search_docs", case.steps[0].args, output)]
    choice = post(base_url, {"messages": messages, "tools": TOOLS})
    assert json.loads(choice["message"]["content"])["sources"] == ["ingestion-service.md"]


def test_unknown_question_gets_a_fixed_reply(base_url):
    choice = post(base_url, {"messages": [{"role": "user", "content": "What is the meaning of life?"}], "tools": TOOLS})
    assert json.loads(choice["message"]["content"]) == {"answer": UNKNOWN_QUESTION_REPLY, "sources": []}


def test_streaming_returns_server_sent_events(base_url):
    body = {"messages": [{"role": "user", "content": GPU.question}], "tools": TOOLS, "stream": True}
    request = urllib.request.Request(
        f"{base_url}/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request) as response:
        events = [line[6:] for line in response.read().decode().splitlines() if line.startswith("data: ")]
    assert events[-1] == "[DONE]"
    first = json.loads(events[0])["choices"][0]["delta"]
    assert first["tool_calls"][0]["function"]["name"] == "search_docs"
