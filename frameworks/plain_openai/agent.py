"""Research assistant with no agent framework: the OpenAI Python SDK and a loop you can read in one screen."""

import json
import sys

from openai import OpenAI
from pydantic import BaseModel, Field

import research_task
from research_task import ResearchResult, Step


class ResearchAnswer(BaseModel):
    answer: str = Field(description="Short answer to the question.")
    sources: list[str] = Field(description="Note file names the answer relies on.")


TOOL_FUNCTIONS = {"calculator": research_task.calculator, "search_docs": research_task.search_docs}

# Without a framework you write the JSON schemas yourself. That is the main cost, and also the main control.
TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "calculator",
            "description": "Evaluate an arithmetic expression such as '1.84 * 24 * 30'.",
            "parameters": {
                "type": "object",
                "properties": {"expression": {"type": "string"}},
                "required": ["expression"],
                "additionalProperties": False,
            },
            "strict": True,
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_docs",
            "description": "Search the team's notes by keyword and return matching excerpts with their file names.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
                "additionalProperties": False,
            },
            "strict": True,
        },
    },
]


def run(question: str) -> ResearchResult:
    config = research_task.settings()
    client = OpenAI(base_url=config.base_url, api_key=config.api_key)
    messages = [
        {"role": "system", "content": research_task.load_instructions()},
        {"role": "user", "content": question},
    ]
    steps = []
    for _ in range(config.max_steps):
        # parse() sends the Pydantic model as a JSON schema response_format and validates the reply.
        message = (
            client.chat.completions.parse(
                model=config.model, messages=messages, tools=TOOL_SCHEMAS, response_format=ResearchAnswer, temperature=0
            )
            .choices[0]
            .message
        )
        if not message.tool_calls:
            if message.parsed is None:
                raise RuntimeError(f"model returned no structured answer: {message.content!r}")
            return ResearchResult(answer=message.parsed.answer, sources=message.parsed.sources, steps=steps)
        messages.append(message.model_dump(exclude_none=True, exclude={"parsed"}))
        for call in message.tool_calls:
            args = json.loads(call.function.arguments)
            function = TOOL_FUNCTIONS.get(call.function.name)
            # Bad tool names or arguments go back to the model as an error, so it can correct itself.
            try:
                output = function(**args) if function else f"error: unknown tool {call.function.name}"
            except TypeError as exc:
                output = f"error: {exc}"
            steps.append(Step(tool=call.function.name, args=args, output=output))
            messages.append({"role": "tool", "tool_call_id": call.id, "content": output})
    raise RuntimeError(f"no answer after {config.max_steps} model calls")


if __name__ == "__main__":
    print(run(" ".join(sys.argv[1:]) or "What is 17.5% of 2,340?"))
