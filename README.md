# AI Agent Frameworks Compared: One Agent Built in LangGraph, CrewAI, OpenAI Agents SDK, Google ADK, Pydantic AI and Mastra

One small agent, built eight times: with no framework, LangGraph, the OpenAI Agents SDK, Pydantic AI, CrewAI, Google ADK, the Vercel AI SDK and Mastra. Same task, same tools, same five test questions, same checks. Every number below was measured by a script in this repository, and every implementation runs offline, with no API key.

It is for developers choosing an AI agent framework in Python or TypeScript. It answers "which AI agent framework should I use?" with code you can run and read side by side, rather than with feature lists. It does not measure model quality. Read [What the fake server does and does not test](#what-the-fake-server-does-and-does-not-test) before drawing conclusions.

## Contents

- [The task](#the-task)
- [Quick start](#quick-start)
- [Using a real model](#using-a-real-model)
- [Results](#results)
- [Which framework for which situation](#which-framework-for-which-situation)
- [FAQ](#faq)
- [What the fake server does and does not test](#what-the-fake-server-does-and-does-not-test)
- [Not yet implemented](#not-yet-implemented)
- [Repository layout](#repository-layout)
- [Related repositories](#related-repositories)
- [Contributing](#contributing)
- [License](#license)

## The task

A research assistant for an engineering team. It has two tools and must return a structured answer.

| Tool | What it does |
|---|---|
| `calculator(expression)` | Evaluates arithmetic such as `1.84 * 24 * 30`. It walks the syntax tree and allows numbers and operators only, never `eval`. |
| `search_docs(query)` | Keyword search over eight short Markdown notes in [research_task/corpus/deploy-process.md](research_task/corpus/deploy-process.md) and its seven siblings (retry policy, GPU costs, retention, deploys and so on). Returns the best one or two notes with their file names. |

The final answer has the same shape everywhere:

| Field | Filled by |
|---|---|
| `answer` | The model, through the framework's structured-output feature, validated by Pydantic or Zod |
| `sources` | The model: the note files the answer relies on |
| `steps` | The program, from the framework's own record of tool calls, not from the model's claims |

The five golden questions, defined once in [research_task/golden.py](research_task/golden.py):

| ID | Question | What it exercises |
|---|---|---|
| `lookup` | How many times does the ingestion service retry a failed batch before it goes to the dead-letter queue? | One search, one cited source |
| `arithmetic` | What is 17.5% of 2,340? | One calculator call; the answer must contain the tool's output |
| `lookup_then_calculate` | What would one on-demand GPU node cost for 30 days running around the clock? | Search, then calculate with the number found |
| `compare_two_notes` | Which do we keep longer, archived logs or downsampled metrics? | Two searches, two sources |
| `not_in_notes` | Who is on call for the billing team this week? | A search that finds nothing; the answer must say so and cite nothing |

Each framework's test runs all five against the fake server and checks the exact tool calls and arguments, the tool outputs, the answer text and the sources. It also checks that both tools reached the model with the right argument schema, and that nothing tried to reach the network beyond the fake server.

## Quick start

You need Python 3.13, [uv](https://docs.astral.sh/uv/), Node.js 24 and `make`. From a clone of this repository:

```bash
make setup     # one virtualenv per Python framework, npm installs for the TypeScript ones
make test      # shared tests, then every framework's golden tests
```

To run one agent by hand, start the fake server in one terminal:

```bash
make fake-llm  # serves an OpenAI-compatible API on http://127.0.0.1:8101/v1
```

and ask a golden question in another:

```bash
cd frameworks/langgraph
.venv/bin/python agent.py "What is 17.5% of 2,340?"
```

```text
ResearchResult(answer='17.5% of 2,340 is 409.5.', sources=[], steps=[Step(tool='calculator', args={'expression': '2340 * 0.175'}, output='409.5')])
```

The TypeScript agents run the same way: `node frameworks/typescript_mastra/agent.ts "What is 17.5% of 2,340?"`.

To test one framework only, pass its folder name: `make test-python PY_FRAMEWORKS=crewai` or `make test-node TS_FRAMEWORKS=typescript_ai_sdk`.

## Using a real model

Every implementation reads the same environment variables, so switching from the fake server to a real model is a configuration change, not a code change.

| Variable | Default | Meaning |
|---|---|---|
| `LLM_BASE_URL` | `http://127.0.0.1:8101/v1` | Any OpenAI-compatible Chat Completions endpoint |
| `LLM_MODEL` | `fake-research-model` | Model name sent to that endpoint |
| `LLM_API_KEY` | `not-needed` | API key for that endpoint |
| `AGENT_MAX_STEPS` | `8` | Cap on model calls per question (each framework spells this differently; see the step limit table) |

OpenAI:

```bash
export LLM_BASE_URL=https://api.openai.com/v1 LLM_MODEL=<a model that supports tool calling> LLM_API_KEY=<your key>
```

Ollama, through its OpenAI-compatible endpoint (pick a model tag that supports tool calling, and set its context length; Ollama's default may be too small):

```bash
export LLM_BASE_URL=http://localhost:11434/v1 LLM_MODEL=<model:tag> LLM_API_KEY=ollama
```

> [!NOTE]
> The measured results and tests in this repository were produced against the fake server only. Runs against a real model were not part of this measurement, so a given framework and model pairing may still fail on, for example, strict JSON schemas or parallel tool calls. The golden tests compare exact tool arguments, so expect them to fail against a real model even when its answer is good.

## Results

<!-- results:start -->
Measured on 2026-11-29 with Python 3.13.18 and Node 24.22.0 on macOS 27.2.1 (arm64). Produced by [scripts/compare.py](scripts/compare.py); raw data in [results/2026-11-29/comparison.json](results/2026-11-29/comparison.json). How each number is taken: [docs/METHOD.md](docs/METHOD.md).

| Framework | Version tested | Test suite | Model calls for 5 questions | Final answer requested as | Lines of code | Installed packages | Install size | Cold import |
|---|---|---|---|---|---:|---:|---:|---:|
| [No framework (OpenAI SDK)](docs/no-framework.md) (Python) | openai 3.60.0 | 7 passed, 0 failed | 12 | JSON schema (response_format) | 73 | 14 | 19 MB | 0.17 s |
| [LangGraph](docs/langgraph.md) (Python) | langgraph 1.2.24, langchain-openai 1.8.5 | 7 passed, 0 failed | 17 | extra call with JSON schema | 56 | 43 | 43 MB | 0.39 s |
| [OpenAI Agents SDK](docs/openai-agents-sdk.md) (Python) | openai-agents 0.26.0 | 7 passed, 0 failed | 12 | JSON schema (response_format) | 53 | 38 | 45 MB | 0.45 s |
| [Pydantic AI](docs/pydantic-ai.md) (Python) | pydantic-ai-slim 2.77.0 | 7 passed, 0 failed | 12 | output tool call | 44 | 26 | 41 MB | 0.36 s |
| [CrewAI](docs/crewai.md) (Python) | crewai 1.15.45 | 7 passed, 0 failed | 12 | schema in prompt, JSON parsed from text | 56 | 119 | 492 MB | 0.71 s |
| [Google ADK](docs/google-adk.md) (Python) | google-adk 2.15.1, litellm 1.111.0 | 8 passed, 0 failed | 12 | JSON schema (response_format) | 54 | 84 | 265 MB | 0.37 s |
| [Vercel AI SDK](docs/vercel-ai-sdk.md) (TypeScript) | ai 7.0.184, @ai-sdk/openai-compatible 3.0.96 | 8 passed, 0 failed | 12 | JSON schema (response_format) | 54 | 12 | 19 MB | 0.06 s |
| [Mastra](docs/mastra.md) (TypeScript) | @mastra/core 1.86.0 | 8 passed, 0 failed | 12 | JSON schema (response_format) | 57 | 146 | 81 MB | 0.20 s |

Step limit: the GPU question needs three model calls. With `AGENT_MAX_STEPS=2` each implementation ends like this:

| Framework | Limit setting used | Outcome | Model calls made |
|---|---|---|---:|
| No framework (OpenAI SDK) | `for` loop over `max_steps` | raised RuntimeError | 2 |
| LangGraph | `recursion_limit` (graph steps) | raised GraphRecursionError | 2 |
| OpenAI Agents SDK | `max_turns` | raised MaxTurnsExceeded | 2 |
| Pydantic AI | `UsageLimits(request_limit=...)` | raised UsageLimitExceeded | 2 |
| CrewAI | `Agent(max_iter=...)` | returned an answer | 3 |
| Google ADK | `RunConfig(max_llm_calls=...)` | raised LlmCallsLimitExceededError | 2 |
| Vercel AI SDK | `stopWhen: isStepCount(...)` | raised NoOutputGeneratedError | 2 |
| Mastra | `maxSteps` | raised Error | 2 |

Project facts from the GitHub API and the package registries, read on 2026-11-29:

| Framework | Repository | Stars | Licence (GitHub / package) | Last push | Latest GitHub release | Tested version published |
|---|---|---:|---|---|---|---|
| No framework (OpenAI SDK) | [openai/openai-python](https://github.com/openai/openai-python) | 32,268 | Apache-2.0 / Apache-2.0 | 2026-11-26 | `v3.60.0` (2026-11-26) | 2026-11-26 |
| LangGraph | [langchain-ai/langgraph](https://github.com/langchain-ai/langgraph) | 45,541 | MIT / MIT | 2026-11-26 | `cli==0.4.44` (2026-11-25) | 2026-11-20 |
| OpenAI Agents SDK | [openai/openai-agents-python](https://github.com/openai/openai-agents-python) | 30,910 | MIT / MIT | 2026-11-28 | `v0.26.0` (2026-11-24) | 2026-11-24 |
| Pydantic AI | [pydantic/pydantic-ai](https://github.com/pydantic/pydantic-ai) | 21,437 | MIT / MIT | 2026-11-28 | `v2.77.0` (2026-11-27) | 2026-11-28 |
| CrewAI | [crewAIInc/crewAI](https://github.com/crewAIInc/crewAI) | 61,339 | MIT / not declared | 2026-11-28 | `1.15.45` (2026-11-24) | 2026-11-24 |
| Google ADK | [google/adk-python](https://github.com/google/adk-python) | 22,407 | Apache-2.0 / Apache Software License | 2026-11-28 | `v2.15.1` (2026-11-25) | 2026-11-25 |
| Vercel AI SDK | [vercel/ai](https://github.com/vercel/ai) | 28,269 | NOASSERTION / Apache-2.0 | 2026-11-28 | `@ai-sdk/workflow-harness@1.0.196` (2026-11-27) | 2026-11-27 |
| Mastra | [mastra-ai/mastra](https://github.com/mastra-ai/mastra) | 29,876 | NOASSERTION / Apache-2.0 | 2026-11-28 | `@mastra/core@1.86.0` (2026-11-25) | 2026-11-25 |
<!-- results:end -->

How to read this table, briefly (the full method and its limits are in [docs/METHOD.md](docs/METHOD.md)):

- **Lines of code** count only the framework's `agent.py` or `agent.ts`: lines that hold code, leaving out blank lines, comment lines and docstrings. The shared tools, prompts and tests are excluded for every framework.
- **Installed packages** and **Install size** come from a fresh install of the runtime requirements alone into an empty environment, without the test tools. Size is the total size of the installed files.
- **Cold import** is the median of seven fresh processes importing the agent module, after one discarded warm-up run. It shows start-up cost, not run speed.
- **Model calls** and **Final answer requested as** come from the requests each framework actually sent to the fake server while answering the five golden questions.
- **Test suite** counts every test in the framework's file: the five golden questions, the tool-schema check and the network check, plus one LiteLLM check for Google ADK and a tools parity check for the TypeScript ports.

## Which framework for which situation

These are judgements, drawn from the measurements above and from building the same agent eight times. Each per-framework note, such as [docs/langgraph.md](docs/langgraph.md), lists the friction behind them.

| Your situation | Start with | Why, from this repository |
|---|---|---|
| One agent, a few tools, Python, and you want to see every request | [No framework](docs/no-framework.md) | Smallest Python install; the whole loop is one readable function. You write the tool schemas, the loop, the step limit and the error handling yourself. |
| Typed Python, the least code, and you may switch model providers | [Pydantic AI](docs/pydantic-ai.md) | Fewest lines of the Python frameworks. Tool schemas come from type hints and docstrings; the output type is a Pydantic model. |
| Control flow you want to draw: branches, loops, retries, human approval, resumable runs | [LangGraph](docs/langgraph.md) | The agent is an explicit graph of nodes and edges, so the flow is in your code rather than inside a loop you cannot see. Its README lists durable execution and human-in-the-loop; this repository does not exercise them. |
| Mostly OpenAI models, and you want handoffs between agents, guardrails or OpenAI's trace viewer | [OpenAI Agents SDK](docs/openai-agents-sdk.md) | Small API. Works with other servers through its Chat Completions model class. Turn tracing off if nothing should leave your machine. |
| Role-based "crews" of agents with tasks, and install size does not matter | [CrewAI](docs/crewai.md) | The role, goal and backstory model fits that style. It was by far the largest install here, and its anonymous telemetry stays on until you switch it off with an environment variable. |
| Gemini or Google Cloud, or ADK's workflow runtime | [Google ADK](docs/google-adk.md) | Built around Gemini. Other models go through LiteLLM, which made up most of its install size here. |
| TypeScript, and you want a library rather than a framework | [Vercel AI SDK](docs/vercel-ai-sdk.md) | Smallest install and fastest import of everything measured. |
| TypeScript, and you want an application framework (agents, workflows, memory, a dev studio) | [Mastra](docs/mastra.md) | Accepts any OpenAI-compatible URL with no extra provider package. Check for a missing answer at the step limit; it does not raise. |

## FAQ

### What is the best AI agent framework in 2026?

Start from the smallest thing that does the job. For one agent with a handful of tools, the difference between these frameworks is a few dozen lines: every implementation here is between 44 and 73 lines of code. The difference that matters more is what each one brings with it, and how it fails. Look at the install size, the way it asks for structured output, and the step limit table above, then pick the row in [Which framework for which situation](#which-framework-for-which-situation) closest to your case. If you are still unsure, build the golden task yourself in your two candidates: this repository gives you the tools, questions and tests to do that in an afternoon.

### Do I need an agent framework at all?

Not for a single tool-calling agent. The [no-framework version](frameworks/plain_openai/agent.py) uses only the OpenAI Python SDK and passes the same tests. It is the longest implementation here, mainly because it spells out the two tool schemas by hand, and it has the smallest Python install. A framework starts paying for itself when you need things you would otherwise build: persistence and resumable runs, human approval steps, multi-agent handoffs, tracing, or switching between many model providers.

### LangGraph vs CrewAI: which should I use?

They sit at different levels. LangGraph is low level: you define state, nodes and edges, and the graph runs exactly what you wrote ([agent.py](frameworks/langgraph/agent.py)). CrewAI is high level: you describe agents by role, goal and backstory, give them tasks, and the crew runs them ([agent.py](frameworks/crewai/agent.py)). In this repository LangGraph installed far fewer packages and much less on disk than CrewAI, and its control flow is visible in the code. CrewAI asked for the final answer by putting the JSON schema in the prompt and parsing the reply, where LangGraph used the model's JSON schema mode. Choose LangGraph when you want control over the flow, CrewAI when the role-and-task model matches how you think about the problem.

### OpenAI Agents SDK vs LangGraph: which should I use?

The OpenAI Agents SDK gives you an agent loop with a small API: an `Agent` with instructions, tools and an output type, run by `Runner` ([agent.py](frameworks/openai_agents/agent.py)). LangGraph makes you build the loop as a graph ([agent.py](frameworks/langgraph/agent.py)). For this task the SDK needed fewer lines and no graph wiring; LangGraph's version made one extra model call per question because of how it formats the final answer (a choice in this implementation, explained in [docs/langgraph.md](docs/langgraph.md)). Two things to know about the SDK: its default model class speaks OpenAI's Responses API, so other servers need `OpenAIChatCompletionsModel`, and its tracing tried to upload to OpenAI in this setup until it was turned off ([details](docs/openai-agents-sdk.md)).

### Pydantic AI vs OpenAI Agents SDK: which should I use?

Both are small, typed agent loops with structured output. Of the Python frameworks, Pydantic AI had the shortest implementation here and the fewest installed packages. By default it returns structured output by offering the model a `final_result` tool, while the Agents SDK uses JSON schema mode. Both worked with an OpenAI-compatible server without extra packages.

### Which TypeScript agent framework: Vercel AI SDK or Mastra?

The Vercel AI SDK is a library: `ToolLoopAgent`, tools and an output schema, with a very small install ([agent.ts](frameworks/typescript_ai_sdk/agent.ts)). Mastra is a framework that brings agents, workflows, memory and a development studio ([agent.ts](frameworks/typescript_mastra/agent.ts)); its install was several times larger here. Both read a Zod schema for the answer and send it as a JSON schema. Note that Mastra depends on the AI SDK's provider packages, so the two are related rather than rivals.

### Can I use these frameworks with Ollama or other local models?

All eight implementations here talk to any OpenAI-compatible Chat Completions server through `LLM_BASE_URL`; see [Using a real model](#using-a-real-model). Some need a specific route to do it: the OpenAI Agents SDK needs `OpenAIChatCompletionsModel`, Google ADK goes through LiteLLM, and the Vercel AI SDK needs `@ai-sdk/openai-compatible`. Whether your local model calls tools reliably is a separate question that this repository does not test.

### Why is CrewAI's install so large?

In the measured install, the two largest packages were `lancedb`, which `crewai` lists as a direct dependency, and `pyarrow`, which `lancedb` requires. This repository's agent does not use either. The per-package sizes are in the `largest` field of the results JSON.

### Are these benchmarks of model quality or speed?

No. The fake server returns scripted replies, so answer quality, latency and token use are not measured. See the next section.

## What the fake server does and does not test

[research_task/fake_llm.py](research_task/fake_llm.py) is a deterministic OpenAI-compatible server, standard library only. For each golden question it plays a script: return this tool call, then that one, then the final answer. The final answer is built from the tool results the framework actually sent back, so a broken tool or a lost tool result changes the answer and fails the test.

| It tests | It does not test |
|---|---|
| That the framework sends both tools with the right argument schema | Whether a real model would choose the right tool |
| That tool calls run and their results return to the model | Answer quality, reasoning or hallucination |
| That the final answer is parsed into the schema | Latency, token use or cost |
| How the framework asks for structured output, and how many calls it makes | Streaming, retries and rate limits against a real provider |
| That nothing else goes out to the network (Python sockets and JavaScript `fetch`) | Network calls made from native code, which the guard cannot see (see [docs/METHOD.md](docs/METHOD.md)) |

## Not yet implemented

All the frameworks this round set out to cover were implemented and pass. These widely used ones have not been attempted yet; they are listed so their absence is not mistaken for a verdict.

| Framework | Status |
|---|---|
| LangChain `create_agent` (the higher-level agent API in the `langchain` package) | Not attempted. The LangGraph entry builds the graph directly instead. |
| LlamaIndex agents | Not attempted |
| Hugging Face smolagents | Not attempted |
| Microsoft AutoGen and Semantic Kernel | Not attempted |
| Agno | Not attempted |
| AWS Strands Agents | Not attempted |
| OpenAI Agents SDK for TypeScript, LangGraph.js | Not attempted |

Pull requests that add one are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).

## Repository layout

```text
research_task/        the shared task: tools, corpus, golden questions, fake server, test harness
  tools.py, tools.ts    the two tools (the TypeScript file is a port, checked against Python)
  fake_llm.py           the deterministic OpenAI-compatible server
  testing.py, testing.ts  the checks every framework's tests run
frameworks/<name>/    one implementation per folder: agent.py or agent.ts, pinned dependencies, tests
scripts/compare.py    measures everything and rewrites the results table above
results/<date>/       the measured data, as JSON and Markdown
docs/                 method, and one note per framework
tests/                tests for the tools, the fake server and the harness itself
```

## Related repositories

- [production-ai-backend](https://github.com/arslanramay/production-ai-backend) — go here to see how to put an LLM behind a FastAPI API with keys, rate limits and retries
- [mcp-server-cookbook](https://github.com/arslanramay/mcp-server-cookbook) — go here to give an agent tools through the Model Context Protocol
- [rag-pipeline-cookbook](https://github.com/arslanramay/rag-pipeline-cookbook) — go here to give an agent retrieval over your own documents
- [llm-evals-and-guardrails-guide](https://github.com/arslanramay/llm-evals-and-guardrails-guide) — go here to test agents and defend them against prompt injection
- [awesome-typescript-ai-agents](https://github.com/arslanramay/awesome-typescript-ai-agents) — go here for more TypeScript agent libraries and examples
- [awesome-gcp-ai-engineering](https://github.com/arslanramay/awesome-gcp-ai-engineering) — go here for more on Google ADK and agents on Google Cloud
- [awesome-aws-ai-engineering](https://github.com/arslanramay/awesome-aws-ai-engineering) — go here for agents on AWS, including Strands Agents, which is not covered here
- [ai-engineering-toolkit](https://github.com/arslanramay/ai-engineering-toolkit) — go here for a wider list of tools for building LLM apps

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Corrections to a framework's implementation are especially welcome: if a framework looks worse here than it should, the fix belongs in its `agent.py`, and the numbers will follow.

## License

[MIT](LICENSE).
