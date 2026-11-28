"""A deterministic, OpenAI-compatible chat completions server that plays the golden scripts.

It exists so every framework can be run and tested with no API key and no network. It checks
wiring (tool schemas, tool-call round trips, structured output), not model quality: it does not
read or reason about anything except which golden question was asked and which tools have run.

How a request is answered:

1. Find the golden question in the messages. Unknown questions get a fixed reply.
2. Count the tool results already in the conversation (from `role: tool` messages).
3. If the script has a tool call left, return it as a `tool_calls` message.
4. Otherwise build the final answer from the template, the real tool outputs and the
   `source:` lines that `search_docs` returned, and deliver it in whatever shape the
   request asks for: JSON content when `response_format` is set, a call to the framework's
   output tool when one is offered, or JSON text otherwise.

Run it on its own with `python -m research_task.fake_llm --port 8101`.
"""

import argparse
import json
import re
import socket
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from research_task.golden import GoldenCase, find_case

DOMAIN_TOOLS = ("calculator", "search_docs")
UNKNOWN_QUESTION_REPLY = (
    "The fake LLM server only has scripts for the golden questions in research_task/golden.py. "
    "Set LLM_BASE_URL, LLM_MODEL and LLM_API_KEY to use a real model."
)
# A fixed timestamp keeps responses byte-for-byte reproducible.
CREATED = 1767225600


def _text(content: Any) -> str:
    """Flatten OpenAI message content, which may be a string or a list of typed parts."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(part.get("text", "") for part in content if isinstance(part, dict))
    return str(content)


def _tool_output(content: Any) -> str:
    text = _text(content)
    # Some frameworks send a tool's return value as JSON, e.g. ADK sends {"result": "..."}.
    try:
        decoded = json.loads(text)
    except json.JSONDecodeError:
        return text
    if isinstance(decoded, dict) and isinstance(decoded.get("result"), str):
        return decoded["result"]
    return decoded if isinstance(decoded, str) else text


def _completed_tool_calls(messages: list[dict[str, Any]]) -> list[tuple[str, dict[str, Any], str]]:
    """Return (name, args, output) for each domain tool call that already has a result, in order."""
    issued: dict[str, tuple[str, dict[str, Any]]] = {}
    done = []
    for message in messages:
        for call in message.get("tool_calls") or []:
            function = call.get("function", {})
            try:
                args = json.loads(function.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            issued[call.get("id", "")] = (function.get("name", ""), args)
        if message.get("role") == "tool":
            name, args = issued.get(message.get("tool_call_id", ""), ("", {}))
            if name in DOMAIN_TOOLS:
                done.append((name, args, _tool_output(message.get("content"))))
    return done


def _output_tool_already_called(messages: list[dict[str, Any]], tool_name: str) -> bool:
    return any(
        call.get("function", {}).get("name") == tool_name
        for message in messages
        for call in message.get("tool_calls") or []
    )


def _find_output_tool(tools: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Pick the tool a framework offers for the final structured answer, if any.

    Frameworks name it differently (Pydantic AI uses `final_result`, LangChain uses the schema's
    class name), so look for any non-domain tool whose schema mentions an `answer` field.
    """
    for tool in tools:
        function = tool.get("function", {})
        if function.get("name") in DOMAIN_TOOLS:
            continue
        if '"answer"' in json.dumps(function.get("parameters", {})):
            return function
    return None


def _shape_for_schema(payload: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    properties = parameters.get("properties", {})
    if "answer" in properties or len(properties) != 1:
        return payload
    # Some frameworks wrap the output model in a single field; follow that wrapper.
    return {next(iter(properties)): payload}


def final_payload(case: GoldenCase | None, done: list[tuple[str, dict[str, Any], str]]) -> dict[str, Any]:
    if case is None:
        return {"answer": UNKNOWN_QUESTION_REPLY, "sources": []}
    outputs = {f"step{i}": output for i, (_, _, output) in enumerate(done)}
    sources: list[str] = []
    for name, _, output in done:
        # Cite the top hit of each search, the way a careful model would.
        match = re.search(r"^source: (\S+)$", output, re.MULTILINE) if name == "search_docs" else None
        if match and match.group(1) not in sources:
            sources.append(match.group(1))
    try:
        answer = case.answer_template.format(**outputs)
    except (KeyError, IndexError):
        answer = case.answer_template
    return {"answer": answer, "sources": sources}


def respond(body: dict[str, Any]) -> dict[str, Any]:
    """Build the assistant message for one chat completions request."""
    messages = body.get("messages", [])
    case = find_case(" ".join(_text(m.get("content")) for m in messages if m.get("role") in ("user", "system")))
    done = _completed_tool_calls(messages)
    call_index = sum(len(m.get("tool_calls") or []) for m in messages)

    if case is not None and len(done) < len(case.steps) and body.get("tools"):
        step = case.steps[len(done)]
        return {
            "role": "assistant",
            "content": None,
            "tool_calls": [_tool_call(f"call_{case.id}_{call_index}", step.tool, step.args)],
        }

    payload = final_payload(case, done)
    output_tool = _find_output_tool(body.get("tools") or [])
    if output_tool and not body.get("response_format") and not _output_tool_already_called(messages, output_tool["name"]):
        args = _shape_for_schema(payload, output_tool.get("parameters", {}))
        return {
            "role": "assistant",
            "content": None,
            "tool_calls": [_tool_call(f"call_final_{call_index}", output_tool["name"], args)],
        }
    return {"role": "assistant", "content": json.dumps(payload)}


def _tool_call(call_id: str, name: str, args: dict[str, Any]) -> dict[str, Any]:
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


def _usage(body: dict[str, Any], message: dict[str, Any]) -> dict[str, int]:
    # Rough token counts (4 characters a token). Deterministic, so nothing downstream is flaky.
    prompt = len(json.dumps(body.get("messages", []))) // 4
    completion = len(json.dumps(message)) // 4
    return {"prompt_tokens": prompt, "completion_tokens": completion, "total_tokens": prompt + completion}


class _Handler(BaseHTTPRequestHandler):
    server: "FakeLLMServer"

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _send_json(self, status: int, data: dict[str, Any]) -> None:
        raw = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        # For tests in other processes (the TypeScript suite) that cannot read server.requests directly.
        if self.path == "/_debug/requests":
            self._send_json(200, {"requests": self.server.requests})
        elif self.path.rstrip("/").endswith("/models"):
            self._send_json(200, {"object": "list", "data": [{"id": "fake-research-model", "object": "model"}]})
        else:
            self._send_json(404, {"error": {"message": "not found"}})

    def do_POST(self) -> None:
        if not self.path.rstrip("/").endswith("/chat/completions"):
            self._send_json(404, {"error": {"message": f"only /chat/completions is implemented, got {self.path}"}})
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._send_json(400, {"error": {"message": "request body is not JSON"}})
            return
        self.server.requests.append(body)
        message = respond(body)
        finish = "tool_calls" if message.get("tool_calls") else "stop"
        model = body.get("model", "fake-research-model")
        usage = _usage(body, message)
        if body.get("stream"):
            self._stream(model, message, finish, usage, body)
            return
        self._send_json(
            200,
            {
                "id": f"chatcmpl-fake-{len(self.server.requests)}",
                "object": "chat.completion",
                "created": CREATED,
                "model": model,
                "choices": [{"index": 0, "message": message, "finish_reason": finish, "logprobs": None}],
                "usage": usage,
            },
        )

    def _stream(
        self, model: str, message: dict[str, Any], finish: str, usage: dict[str, int], body: dict[str, Any]
    ) -> None:
        # The whole message goes out as one delta; clients only need valid SSE framing, not realistic pacing.
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        base = {"id": f"chatcmpl-fake-{len(self.server.requests)}", "object": "chat.completion.chunk",
                "created": CREATED, "model": model}
        delta: dict[str, Any] = {"role": "assistant", "content": message.get("content") or ""}
        if message.get("tool_calls"):
            delta["tool_calls"] = [{"index": i, **call} for i, call in enumerate(message["tool_calls"])]
        chunks = [
            {**base, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
            {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": finish}]},
        ]
        if (body.get("stream_options") or {}).get("include_usage"):
            chunks.append({**base, "choices": [], "usage": usage})
        for chunk in chunks:
            self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


class FakeLLMServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int) -> None:
        super().__init__(("127.0.0.1", port), _Handler)
        # Every request body, so tests can check what the framework actually sent.
        self.requests: list[dict[str, Any]] = []
        # Filled by research_task.testing with any non-local network attempt it blocked.
        self.blocked: list[str] = []

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}/v1"


def find_free_port(start: int = 8101, attempts: int = 200) -> int:
    for port in range(start, start + attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise RuntimeError(f"no free port between {start} and {start + attempts}")


@contextmanager
def running_server(port: int | None = None) -> Iterator[FakeLLMServer]:
    """Run the server on a background thread for the duration of a `with` block."""
    server = FakeLLMServer(port or find_free_port())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8101)
    args = parser.parse_args()
    server = FakeLLMServer(args.port)
    print(f"fake LLM server on {server.base_url}  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
