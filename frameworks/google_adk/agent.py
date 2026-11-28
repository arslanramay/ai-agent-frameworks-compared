"""Research assistant with Google's Agent Development Kit, reaching an OpenAI-compatible server through LiteLLM."""

import asyncio
import os
import sys

# LiteLLM downloads its model price list from GitHub when it is imported, using native code that
# Python-level network guards cannot see. Use the copy bundled with the package instead.
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

from google.adk.agents import LlmAgent, RunConfig  # noqa: E402
from google.adk.models.lite_llm import LiteLlm  # noqa: E402
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import types  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

import research_task  # noqa: E402
from research_task import ResearchResult, Step  # noqa: E402

APP_NAME = "research_assistant"


class ResearchAnswer(BaseModel):
    answer: str = Field(description="Short answer to the question.")
    sources: list[str] = Field(description="Note file names the answer relies on.")


def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression such as '1.84 * 24 * 30'."""
    return research_task.calculator(expression)


def search_docs(query: str) -> str:
    """Search the team's notes by keyword and return matching excerpts with their file names."""
    return research_task.search_docs(query)


def build_agent() -> LlmAgent:
    config = research_task.settings()
    return LlmAgent(
        name=APP_NAME,
        # ADK is built around Gemini; any other provider goes through the LiteLLM wrapper.
        # The "openai/" prefix tells LiteLLM to speak the OpenAI protocol to api_base.
        model=LiteLlm(model=f"openai/{config.model}", api_base=config.base_url, api_key=config.api_key),
        instruction=research_task.load_instructions(),
        # ADK wraps plain functions as tools, reading the schema from type hints and the docstring.
        tools=[calculator, search_docs],
        output_schema=ResearchAnswer,
    )


async def run_async(question: str) -> ResearchResult:
    runner = InMemoryRunner(agent=build_agent(), app_name=APP_NAME)
    session = await runner.session_service.create_session(app_name=APP_NAME, user_id="local")
    message = types.Content(role="user", parts=[types.Part(text=question)])
    run_config = RunConfig(max_llm_calls=research_task.settings().max_steps)

    calls, outputs, final_text = [], {}, ""
    async for event in runner.run_async(
        user_id="local", session_id=session.id, new_message=message, run_config=run_config
    ):
        for part in (event.content.parts if event.content else None) or []:
            if part.function_call:
                calls.append(part.function_call)
            if part.function_response:
                outputs[part.function_response.id] = part.function_response.response
        if event.is_final_response() and event.content and event.content.parts:
            final_text = "".join(part.text or "" for part in event.content.parts)

    # ADK wraps a plain string return value as {"result": "..."} in the function response.
    steps = [
        Step(tool=call.name, args=dict(call.args or {}), output=str((outputs.get(call.id) or {}).get("result", "")))
        for call in calls
    ]
    final = ResearchAnswer.model_validate_json(final_text)
    return ResearchResult(answer=final.answer, sources=final.sources, steps=steps)


def run(question: str) -> ResearchResult:
    return asyncio.run(run_async(question))


if __name__ == "__main__":
    print(run(" ".join(sys.argv[1:]) or "What is 17.5% of 2,340?"))
