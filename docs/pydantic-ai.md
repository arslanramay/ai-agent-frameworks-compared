# Pydantic AI

Tested with `pydantic-ai-slim[openai]` 2.77.0 on Python 3.13. Code: [frameworks/pydantic_ai/agent.py](../frameworks/pydantic_ai/agent.py).

## Mental model

An `Agent` is generic over its dependencies and its output type. You register tools as decorated functions, run the agent, and get back a typed `output`. The README calls it "a typed, extensible agent loop with every model a string swap away". It feels like FastAPI for model calls: type hints become schemas, and validation errors are handled for you.

## The code pattern

```python
model = OpenAIChatModel(config.model, provider=OpenAIProvider(base_url=config.base_url, api_key=config.api_key))
agent = Agent(model, output_type=ResearchAnswer, instructions=research_task.load_instructions())

@agent.tool_plain
def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression such as '1.84 * 24 * 30'."""
    return research_task.calculator(expression)

result = agent.run_sync(question, usage_limits=UsageLimits(request_limit=config.max_steps))
```

`result.output` is a `ResearchAnswer`; `result.all_messages()` holds `ToolCallPart` and `ToolReturnPart` entries for the steps.

## What it sent

No `response_format`. Pydantic AI offered the model a third tool, `final_result`, whose arguments are the output schema, and the run ended when the model called it. This works with any server that supports tool calling, even one without JSON schema mode.

## Strengths seen here

- The shortest Python implementation in the repository, and the fewest installed packages of the Python frameworks.
- `tool_plain` (no run context) and `tool` (with context) make dependencies explicit rather than global.
- `OpenAIProvider(base_url=...)` was all it took to reach the fake server.
- Step and cost limits are one object, `UsageLimits`, and hitting one raised `UsageLimitExceeded` before the over-limit request was sent.

## Friction

- **The output tool shows up in the history.** `final_result` appears as a tool call, with a matching tool return, next to the real tools. The steps extraction filters it out by name.
- **A banner on standard error.** Running `agent.py` from the command line printed a multi-line Pydantic AI banner promoting Logfire observability before the result. It goes to stderr, so piped output is clean, and `PYDANTIC_AI_NO_BANNER=1` hides it.
- **Pick the right package.** `pydantic-ai` installs `pydantic-ai-slim` with a set of extras (Anthropic, Google, Logfire, MCP and more). This repository installs `pydantic-ai-slim[openai]` to measure only what the task needs.

## Step limit

`UsageLimits(request_limit=...)`. With a limit of 2 it raised `pydantic_ai.exceptions.UsageLimitExceeded` ("The next request would exceed the request_limit of 2") after two model calls.

## Links

- [pydantic/pydantic-ai](https://github.com/pydantic/pydantic-ai)
- [Documentation](https://pydantic.dev/docs/ai/)
