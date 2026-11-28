# Comparison, 2026-11-29

Measured on 2026-11-29 with Python 3.13.18 and Node 24.22.0 on macOS 27.2.1 (arm64). Produced by [scripts/compare.py](../../scripts/compare.py); raw data in [results/2026-11-29/comparison.json](../../results/2026-11-29/comparison.json). How each number is taken: [docs/METHOD.md](../../docs/METHOD.md).

| Framework | Version tested | Test suite | Model calls for 5 questions | Final answer requested as | Lines of code | Installed packages | Install size | Cold import |
|---|---|---|---|---|---:|---:|---:|---:|
| [No framework (OpenAI SDK)](../../docs/no-framework.md) (Python) | openai 3.60.0 | 7 passed, 0 failed | 12 | JSON schema (response_format) | 73 | 14 | 19 MB | 0.17 s |
| [LangGraph](../../docs/langgraph.md) (Python) | langgraph 1.2.24, langchain-openai 1.8.5 | 7 passed, 0 failed | 17 | extra call with JSON schema | 56 | 43 | 43 MB | 0.39 s |
| [OpenAI Agents SDK](../../docs/openai-agents-sdk.md) (Python) | openai-agents 0.26.0 | 7 passed, 0 failed | 12 | JSON schema (response_format) | 53 | 38 | 45 MB | 0.45 s |
| [Pydantic AI](../../docs/pydantic-ai.md) (Python) | pydantic-ai-slim 2.77.0 | 7 passed, 0 failed | 12 | output tool call | 44 | 26 | 41 MB | 0.36 s |
| [CrewAI](../../docs/crewai.md) (Python) | crewai 1.15.45 | 7 passed, 0 failed | 12 | schema in prompt, JSON parsed from text | 56 | 119 | 492 MB | 0.71 s |
| [Google ADK](../../docs/google-adk.md) (Python) | google-adk 2.15.1, litellm 1.111.0 | 8 passed, 0 failed | 12 | JSON schema (response_format) | 54 | 84 | 265 MB | 0.37 s |
| [Vercel AI SDK](../../docs/vercel-ai-sdk.md) (TypeScript) | ai 7.0.184, @ai-sdk/openai-compatible 3.0.96 | 8 passed, 0 failed | 12 | JSON schema (response_format) | 54 | 12 | 19 MB | 0.06 s |
| [Mastra](../../docs/mastra.md) (TypeScript) | @mastra/core 1.86.0 | 8 passed, 0 failed | 12 | JSON schema (response_format) | 57 | 146 | 81 MB | 0.20 s |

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
