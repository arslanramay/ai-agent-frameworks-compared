# CrewAI

Tested with `crewai` 1.15.45 on Python 3.13. Code: [frameworks/crewai/agent.py](../frameworks/crewai/agent.py).

## Mental model

You describe agents the way you would describe people on a team: a role, a goal and a backstory, plus the tools they may use. You give them tasks with an expected output, and a `Crew` runs the tasks. For explicit, event-driven control, CrewAI also has Flows, which this repository does not use. This task needs a crew of one agent and one task, which is the smallest thing CrewAI can run.

## The code pattern

```python
llm = LLM(model=f"openai/{config.model}", base_url=config.base_url, api_key=config.api_key, temperature=0)
researcher = Agent(
    role="Research assistant",
    goal="Answer questions from the team's notes, using the calculator for arithmetic.",
    backstory=research_task.load_instructions(),
    tools=[calculator, search_docs],   # @tool("name") functions
    llm=llm,
    max_iter=config.max_steps,
)
task = Task(description=question, expected_output="...", agent=researcher, output_pydantic=ResearchAnswer)
output = Crew(agents=[researcher], tasks=[task]).kickoff()
```

`output.pydantic` is a `ResearchAnswer`; `output.tasks_output[0].messages` holds the agent's chat history in OpenAI message format.

## What it sent

- The system prompt was assembled from the agent: "You are Research assistant. {backstory} Your personal goal is: {goal}".
- The user message was the task description, the expected output, and the JSON schema of `ResearchAnswer` with instructions to answer in that format.
- Tools went out as native function-calling tools, with `strict: true` schemas.
- No `response_format` was sent. The final answer came back as text and CrewAI parsed it into the Pydantic model.

## Strengths seen here

- The role, goal and task vocabulary reads well when the problem really is "several specialists with jobs".
- The final structured answer worked with a server that has no JSON schema mode, because the schema travels in the prompt.
- The task output includes the full message history in a standard format, so steps were easy to extract.

## Friction

- **The largest install measured.** CrewAI pulled in far more packages and disk than any other framework here. The two biggest were `lancedb`, a direct dependency, and `pyarrow`, which `lancedb` requires. The agent here uses neither.
- **Its own `openai` pin.** `crewai` 1.15.45 requires `openai<3`, while every other Python framework here installed `openai` 3.x. It cannot share a virtualenv with them.
- **Telemetry is on by default.** The README documents anonymous telemetry and `OTEL_SDK_DISABLED=true` to turn it off. The code also reads `CREWAI_DISABLE_TELEMETRY` and `CREWAI_TRACING_ENABLED`. All three are set before the import, in case any of them is read while the package loads.
- **Deprecation warnings from inside CrewAI.** A test run emitted 78 `DeprecationWarning`s from CrewAI's own modules (for example, "function_calling_llm is deprecated"), none caused by this code.
- **The iteration limit does not stop the run.** With `max_iter=2` the GPU question still made three model calls and returned a normal answer. With `max_iter=1` CrewAI made one tool call, then a final call without tools, and returned an answer built from half the evidence. That is a design choice (always answer), but it means `max_iter` is a soft budget, not a hard stop.

## Step limit

`Agent(max_iter=...)`. No exception at the limit; see the last friction point and the [results](../README.md#results).

## Links

- [crewAIInc/crewAI](https://github.com/crewAIInc/crewAI)
- [Documentation](https://docs.crewai.com) and [LLM configuration](https://docs.crewai.com/en/concepts/llms)
