"""Research assistant with Pydantic AI: typed output, plain-function tools, an OpenAI-compatible provider."""

import sys

from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.messages import ModelRequest, ModelResponse, ToolCallPart, ToolReturnPart
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.usage import UsageLimits

import research_task
from research_task import ResearchResult, Step


class ResearchAnswer(BaseModel):
    answer: str = Field(description="Short answer to the question.")
    sources: list[str] = Field(description="Note file names the answer relies on.")


def build_agent() -> Agent[None, ResearchAnswer]:
    config = research_task.settings()
    model = OpenAIChatModel(config.model, provider=OpenAIProvider(base_url=config.base_url, api_key=config.api_key))
    agent = Agent(model, output_type=ResearchAnswer, instructions=research_task.load_instructions())

    # tool_plain: these tools need no run context. Pydantic AI builds the JSON schema from the signature
    # and the docstring, and validates the model's arguments against it before calling.
    @agent.tool_plain
    def calculator(expression: str) -> str:
        """Evaluate an arithmetic expression such as '1.84 * 24 * 30'."""
        return research_task.calculator(expression)

    @agent.tool_plain
    def search_docs(query: str) -> str:
        """Search the team's notes by keyword and return matching excerpts with their file names."""
        return research_task.search_docs(query)

    return agent


def run(question: str) -> ResearchResult:
    limits = UsageLimits(request_limit=research_task.settings().max_steps)
    result = build_agent().run_sync(question, usage_limits=limits)
    messages = result.all_messages()
    outputs = {
        part.tool_call_id: str(part.content)
        for m in messages
        if isinstance(m, ModelRequest)
        for part in m.parts
        if isinstance(part, ToolReturnPart)
    }
    steps = [
        Step(tool=part.tool_name, args=part.args_as_dict(), output=outputs[part.tool_call_id])
        for m in messages
        if isinstance(m, ModelResponse)
        for part in m.parts
        # The structured answer also arrives as a tool call (named final_result) with no tool output; skip it.
        if isinstance(part, ToolCallPart) and part.tool_call_id in outputs and part.tool_name != "final_result"
    ]
    return ResearchResult(answer=result.output.answer, sources=result.output.sources, steps=steps)


if __name__ == "__main__":
    print(run(" ".join(sys.argv[1:]) or "What is 17.5% of 2,340?"))
