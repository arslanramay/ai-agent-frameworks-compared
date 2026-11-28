# No framework (OpenAI Python SDK)

Tested with `openai` 3.60.0 and `pydantic` 2.14.4 on Python 3.13. Code: [frameworks/plain_openai/agent.py](../frameworks/plain_openai/agent.py).

This is the baseline. It answers "do I need a framework at all?" by doing the same job with only the provider SDK.

## Mental model

An agent is a loop. Send the conversation and the tool schemas to the model. If it asks for tools, run them, append the results and go round again. If it answers, validate the answer and stop. Everything a framework would hide is in one function you can read.

## The code pattern

```python
for _ in range(config.max_steps):
    message = client.chat.completions.parse(
        model=config.model, messages=messages, tools=TOOL_SCHEMAS, response_format=ResearchAnswer, temperature=0
    ).choices[0].message
    if not message.tool_calls:
        return ResearchResult(answer=message.parsed.answer, sources=message.parsed.sources, steps=steps)
    messages.append(message.model_dump(exclude_none=True, exclude={"parsed"}))
    for call in message.tool_calls:
        ...  # run the tool, record a Step, append a role="tool" message
raise RuntimeError(f"no answer after {config.max_steps} model calls")
```

`chat.completions.parse` turns the Pydantic model into a JSON schema `response_format` and validates the reply into `message.parsed`.

## What it sent

The JSON schema rides along with the tools on every request, and the model either calls a tool or answers in that schema. One model call per tool step plus one for the answer, which is the minimum for this task.

## Strengths seen here

- Smallest Python install of everything measured, and the fastest Python import.
- Nothing is hidden. Every request is visible in the code, so debugging is reading.
- No telemetry, tracing or price lists to switch off.

## Friction

- **You write the tool schemas by hand.** Two small JSON schemas made this the longest implementation in the repository. With many tools, keeping schemas, functions and docstrings in step becomes real work.
- **You own the edge cases.** Unknown tool names, bad arguments, the step limit and a missing structured answer each needed a line of handling. A framework handles these for you, in its own way.
- **No extras.** Persistence, streaming to a UI, tracing, retries with backoff and multi-agent handoffs are all yours to build.

## Step limit

A plain `for` loop. When it runs out the function raises `RuntimeError`, after exactly `max_steps` model calls.

## Links

- [openai/openai-python](https://github.com/openai/openai-python)
