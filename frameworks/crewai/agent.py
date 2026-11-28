"""Research assistant with CrewAI: one agent, one task, a crew of one."""

import json
import os
import sys

# CrewAI sends anonymous telemetry and can offer to upload traces. Off before import, because both
# are set up when the package loads and this project promises no network calls.
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")
os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")

from crewai import LLM, Agent, Crew, Task  # noqa: E402
from crewai.tools import tool  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

import research_task  # noqa: E402
from research_task import ResearchResult, Step  # noqa: E402


class ResearchAnswer(BaseModel):
    answer: str = Field(description="Short answer to the question.")
    sources: list[str] = Field(description="Note file names the answer relies on.")


@tool("calculator")
def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression such as '1.84 * 24 * 30'."""
    return research_task.calculator(expression)


@tool("search_docs")
def search_docs(query: str) -> str:
    """Search the team's notes by keyword and return matching excerpts with their file names."""
    return research_task.search_docs(query)


def build_crew(question: str) -> Crew:
    config = research_task.settings()
    llm = LLM(model=f"openai/{config.model}", base_url=config.base_url, api_key=config.api_key, temperature=0)
    researcher = Agent(
        role="Research assistant",
        goal="Answer questions from the team's notes, using the calculator for arithmetic.",
        backstory=research_task.load_instructions(),
        tools=[calculator, search_docs],
        llm=llm,
        max_iter=research_task.settings().max_steps,
        verbose=False,
    )
    task = Task(
        description=question,
        expected_output="A short answer and the note file names it relies on.",
        agent=researcher,
        output_pydantic=ResearchAnswer,
    )
    return Crew(agents=[researcher], tasks=[task], verbose=False)


def run(question: str) -> ResearchResult:
    output = build_crew(question).kickoff()
    # TaskOutput.messages holds the agent's chat history in OpenAI message format, tool calls included.
    messages = output.tasks_output[0].messages
    outputs = {m["tool_call_id"]: str(m["content"]) for m in messages if m.get("role") == "tool"}
    steps = [
        Step(
            tool=call["function"]["name"],
            args=json.loads(call["function"]["arguments"]),
            output=outputs.get(call["id"], ""),
        )
        for m in messages
        for call in m.get("tool_calls") or []
    ]
    final: ResearchAnswer = output.pydantic
    return ResearchResult(answer=final.answer, sources=final.sources, steps=steps)


if __name__ == "__main__":
    print(run(" ".join(sys.argv[1:]) or "What is 17.5% of 2,340?"))
