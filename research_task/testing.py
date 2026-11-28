"""One set of checks for every framework, so a pass means the same thing everywhere."""

import os
import socket
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from research_task.fake_llm import FakeLLMServer, running_server
from research_task.golden import GOLDEN, GoldenCase
from research_task.result import ResearchResult

__all__ = ["GOLDEN", "GoldenCase", "check_advertised_tools", "check_result", "fake_llm_env"]

_LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


@contextmanager
def _local_network_only(blocked: list[str]) -> Iterator[None]:
    """Refuse DNS lookups and connections to anything but this machine, and record each attempt.

    Some frameworks phone home on import or on first run (telemetry, price lists, trace uploads).
    The offline promise is only real if a test fails when that happens.
    """
    real_getaddrinfo, real_connect = socket.getaddrinfo, socket.socket.connect

    def guarded_getaddrinfo(host, *args, **kwargs):
        if host is not None and str(host) not in _LOCAL_HOSTS:
            blocked.append(f"dns:{host}")
            raise socket.gaierror(f"network blocked by test harness: {host}")
        return real_getaddrinfo(host, *args, **kwargs)

    def guarded_connect(sock, address):
        host = address[0] if isinstance(address, tuple) else address
        if sock.family in (socket.AF_INET, socket.AF_INET6) and str(host) not in _LOCAL_HOSTS:
            blocked.append(f"connect:{host}")
            raise ConnectionRefusedError(f"network blocked by test harness: {host}")
        return real_connect(sock, address)

    socket.getaddrinfo, socket.socket.connect = guarded_getaddrinfo, guarded_connect
    try:
        yield
    finally:
        socket.getaddrinfo, socket.socket.connect = real_getaddrinfo, real_connect


@contextmanager
def fake_llm_env() -> Iterator[FakeLLMServer]:
    """Start the fake server, point the LLM_* settings at it and block other network access.

    Blocked attempts are kept on `server.blocked`; the framework tests assert it stays empty.
    """
    keys = ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
    saved = {key: os.environ.get(key) for key in keys}
    with running_server() as server, _local_network_only(server.blocked):
        os.environ.update(LLM_BASE_URL=server.base_url, LLM_API_KEY="not-needed", LLM_MODEL="fake-research-model")
        try:
            yield server
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value


def check_result(result: ResearchResult, case: GoldenCase) -> None:
    assert isinstance(result, ResearchResult), f"expected ResearchResult, got {type(result).__name__}"
    assert isinstance(result.answer, str) and result.answer, "answer must be a non-empty string"
    for fragment in case.answer_must_contain:
        assert fragment in result.answer, f"{fragment!r} missing from answer {result.answer!r}"
    assert list(result.sources) == list(case.expected_sources), f"sources {result.sources} != {case.expected_sources}"

    called = [(step.tool, step.args) for step in result.steps]
    expected = [(step.tool, step.args) for step in case.steps]
    assert called == expected, f"tool calls {called} != {expected}"
    for index, output in case.expected_outputs.items():
        assert result.steps[index].output.strip() == output, f"step {index} output {result.steps[index].output!r}"


def check_advertised_tools(requests: list[dict[str, Any]]) -> None:
    """Assert the framework sent both tools with the right argument names, as the model would see them."""
    assert requests, "the framework never called the model"
    wanted = {"calculator": "expression", "search_docs": "query"}
    seen: dict[str, dict[str, Any]] = {}
    for body in requests:
        for tool in body.get("tools") or []:
            function = tool.get("function", {})
            seen.setdefault(function.get("name", ""), function.get("parameters", {}))
    for name, argument in wanted.items():
        assert name in seen, f"tool {name!r} was never offered to the model; offered: {sorted(seen)}"
        params = seen[name]
        assert argument in params.get("properties", {}), f"{name} schema lacks {argument!r}: {params}"
        assert argument in params.get("required", []), f"{name} schema does not require {argument!r}: {params}"
