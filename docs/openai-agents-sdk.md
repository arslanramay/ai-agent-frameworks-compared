# OpenAI Agents SDK

Tested with `openai-agents` 0.26.0 on Python 3.13. Code: [frameworks/openai_agents/agent.py](../frameworks/openai_agents/agent.py).

## Mental model

An `Agent` is a model plus instructions, tools, an optional output type, guardrails and handoffs to other agents. A `Runner` runs the loop until the agent produces its final output. The README positions it as a lightweight framework for multi-agent workflows that also supports other providers through the Chat Completions API.

## The code pattern

```python
agent = Agent(
    name="research_assistant",
    instructions=research_task.load_instructions(),
    tools=[calculator, search_docs],          # @function_tool functions
    output_type=ResearchAnswer,
    model=OpenAIChatCompletionsModel(model=config.model, openai_client=AsyncOpenAI(base_url=..., api_key=...)),
)
result = Runner.run_sync(agent, question, max_turns=config.max_steps)
```

`result.final_output` is a `ResearchAnswer`; `result.new_items` holds `ToolCallItem` and `ToolCallOutputItem` objects for the steps.

## What it sent

Every request carried the tools and the output schema as a JSON schema `response_format`. The model either called a tool or answered in the schema, so the call count was the minimum for this task.

## Strengths seen here

- A small surface: one class to configure, one call to run, typed output.
- `@function_tool` built the tool schemas from the signature and docstring; they passed the schema check unchanged.
- Clean, specific errors. Hitting the turn limit raised `MaxTurnsExceeded`.

## Friction

- **The default model class speaks the Responses API.** Most OpenAI-compatible servers, including local ones, implement only Chat Completions. Passing `OpenAIChatCompletionsModel` with your own `AsyncOpenAI` client fixed it.
- **Tracing uploads by default.** With tracing left on and an `OPENAI_API_KEY` in the environment, the run tried to reach `api.openai.com` to upload traces; the offline guard blocked three lookups and the SDK logged "Tracing request failed". `set_tracing_disabled(True)` turns it off. If you use OpenAI and want its trace viewer, leave it on.
- **Run items are not uniform.** For Chat Completions runs, `ToolCallItem.raw_item` is an object with attributes (`.name`, `.arguments`, `.call_id`), while `ToolCallOutputItem.raw_item` is a dict (`["call_id"]`). Extracting steps meant reading the item classes first.

## Step limit

`max_turns` on `Runner.run_sync`. It raised `agents.exceptions.MaxTurnsExceeded` after exactly that many model calls.

## Links

- [openai/openai-agents-python](https://github.com/openai/openai-agents-python)
- [Documentation](https://openai.github.io/openai-agents-python/) and the [tracing page](https://openai.github.io/openai-agents-python/tracing/)
