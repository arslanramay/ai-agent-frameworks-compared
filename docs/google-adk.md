# Google ADK (Agent Development Kit)

Tested with `google-adk` 2.15.1 and `litellm` 1.111.0 on Python 3.13. Code: [frameworks/google_adk/agent.py](../frameworks/google_adk/agent.py).

## Mental model

An `LlmAgent` has a model, an instruction, tools and an optional output schema. A `Runner` executes it inside a session (with an app name, a user ID and a session ID) and streams back events: model messages, function calls, function responses and the final response. The README describes ADK as optimised for Gemini but model-agnostic, and version 2 adds a graph-based workflow runtime, which this repository does not use.

## The code pattern

```python
agent = LlmAgent(
    name=APP_NAME,
    model=LiteLlm(model=f"openai/{config.model}", api_base=config.base_url, api_key=config.api_key),
    instruction=research_task.load_instructions(),
    tools=[calculator, search_docs],     # plain functions
    output_schema=ResearchAnswer,
)
runner = InMemoryRunner(agent=agent, app_name=APP_NAME)
session = await runner.session_service.create_session(app_name=APP_NAME, user_id="local")
async for event in runner.run_async(user_id="local", session_id=session.id, new_message=message,
                                    run_config=RunConfig(max_llm_calls=config.max_steps)):
    ...  # collect function_call / function_response parts and the final response text
```

## What it sent

Requests went out through LiteLLM in OpenAI format, with the tools and a JSON schema `response_format`. Each tool result went back to the model as JSON, `{"result": "..."}`, wrapping the function's string return value.

## Strengths seen here

- Plain Python functions became tools with no decorator; the schema came from type hints and docstrings.
- `output_schema` and tools worked together in one agent (ADK's own docstring notes it enforces the structure on the final output only).
- The event stream is detailed. Every function call and response is an event, which is good for logging and UIs.
- `RunConfig(max_llm_calls=...)` gave a hard cap that raised `LlmCallsLimitExceededError`.

## Friction

- **Non-Gemini models need LiteLLM, installed separately.** `pip install google-adk` does not include it. The `google-adk[extensions]` extra pins `litellm>=1.84,<1.106.3`, but 1.106.2 failed here with "No module named 'mcp'" when the agent ran. The newest LiteLLM, 1.111.0, installed on its own, worked.
- **LiteLLM made most of the install.** It was the largest package in ADK's environment by a wide margin.
- **LiteLLM fetches a price list at import.** It downloads its model price map from GitHub when imported, through native code that the Python socket guard did not see. `LITELLM_LOCAL_MODEL_COST_MAP=True`, set before import, makes it use the bundled copy; a dedicated test checks LiteLLM's own record of the source.
- **Sessions even for one question.** A single question still needs a session service, an app name and a user ID. `InMemoryRunner` keeps that short.
- **Async at the core.** `Runner.run` exists, but its docstring calls it a local-testing convenience and recommends `run_async`. This implementation wraps `run_async` in `asyncio.run`.
- **Final text, then parse.** The final response event carries the JSON as text, so the code validates it with `ResearchAnswer.model_validate_json`.

## Step limit

`RunConfig(max_llm_calls=...)`. With a limit of 2 it raised `LlmCallsLimitExceededError` ("Max number of llm calls limit of `2` exceeded") after two calls.

## Links

- [google/adk-python](https://github.com/google/adk-python)
- [Documentation](https://adk.dev/)
