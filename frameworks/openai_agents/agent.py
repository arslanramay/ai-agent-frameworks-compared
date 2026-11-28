"""Research assistant with the OpenAI Agents SDK, using its Chat Completions model class so any compatible server works."""

import json
import sys

from agents import (
    Agent,
    OpenAIChatCompletionsModel,
    Runner,
    ToolCallItem,
    ToolCallOutputItem,
    function_tool,
    set_tracing_disabled,
)
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

import research_task
from research_task import ResearchResult, Step

# Tracing uploads every run to OpenAI's dashboard by default. Off, so nothing leaves the machine
# when the model is local or fake; turn it back on if you use OpenAI and want the traces.
set_tracing_disabled(True)


class ResearchAnswer(BaseModel):
    answer: str = Field(description="Short answer to the question.")
    sources: list[str] = Field(description="Note file names the answer relies on.")


@function_tool
def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression such as '1.84 * 24 * 30'."""
    return research_task.calculator(expression)


@function_tool
def search_docs(query: str) -> str:
    """Search the team's notes by keyword and return matching excerpts with their file names."""
    return research_task.search_docs(query)


def build_agent() -> Agent:
    config = research_task.settings()
    client = AsyncOpenAI(base_url=config.base_url, api_key=config.api_key)
    return Agent(
        name="research_assistant",
        instructions=research_task.load_instructions(),
        tools=[calculator, search_docs],
        output_type=ResearchAnswer,
        # The default model class speaks the Responses API, which most non-OpenAI servers do not implement.
        model=OpenAIChatCompletionsModel(model=config.model, openai_client=client),
    )


def run(question: str) -> ResearchResult:
    result = Runner.run_sync(build_agent(), question, max_turns=research_task.settings().max_steps)
    outputs = {
        item.raw_item["call_id"]: str(item.output) for item in result.new_items if isinstance(item, ToolCallOutputItem)
    }
    steps = [
        Step(
            tool=item.raw_item.name,
            args=json.loads(item.raw_item.arguments),
            output=outputs.get(item.raw_item.call_id, ""),
        )
        for item in result.new_items
        if isinstance(item, ToolCallItem)
    ]
    final: ResearchAnswer = result.final_output
    return ResearchResult(answer=final.answer, sources=final.sources, steps=steps)


if __name__ == "__main__":
    print(run(" ".join(sys.argv[1:]) or "What is 17.5% of 2,340?"))
