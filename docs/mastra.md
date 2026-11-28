# Mastra

Tested with `@mastra/core` 1.86.0 and `zod` 4.6.7 on Node 24. Code: [frameworks/typescript_mastra/agent.ts](../frameworks/typescript_mastra/agent.ts).

## Mental model

Mastra is a TypeScript application framework: agents, graph-based workflows, memory, RAG, evals and a local Studio UI, which a `Mastra` instance ties together. An `Agent` on its own is enough for this task: instructions, a model and tools, with structured output requested per call. If the AI SDK is like a library such as React Query, Mastra is closer to a full framework such as Next.js.

## The code pattern

```ts
const agent = new Agent({
  id: 'research-assistant',
  name: 'Research assistant',
  instructions,
  model: { providerId: 'research', modelId, url: baseUrl, apiKey },
  tools: { calculator: calculatorTool, search_docs: searchDocsTool },   // createTool({ id, description, inputSchema, execute })
});
const result = await agent.generate(question, { structuredOutput: { schema: ResearchAnswer }, maxSteps: 8 });
```

`result.object` is the typed answer; `result.toolCalls` and `result.toolResults` are stream chunks with the data under `.payload`.

## What it sent

Tools plus a JSON schema `response_format` on every request (Mastra's default; it can also inject the schema into the prompt with `jsonPromptInjection`). One call per step plus the final answer.

## Strengths seen here

- The model router took a plain object with a URL and key for any OpenAI-compatible server. No provider package was needed.
- Like the AI SDK, it ships its documentation inside the package (`node_modules/@mastra/core/dist/docs`), which made checking the 1.x API offline easy.

## Friction

- **No error at the step limit.** With `maxSteps: 2` on a question that needs three calls, `generate` resolved normally with `result.object` undefined and the tool steps it had run. This implementation checks for a missing object and throws, so the outcome in the results table reflects that guard.
- **Chunk-shaped results.** Tool calls and results come back in Mastra's stream chunk format (`call.payload.toolName`, `result.payload.result`), not as flat objects.
- **A much larger install than the AI SDK.** Mastra depends on the AI SDK's provider packages (several major versions side by side) plus its own runtime.
- **Telemetry lives in the `Mastra` class.** The package contains PostHog usage telemetry, switched off with `MASTRA_TELEMETRY_DISABLED`. It is wired into the `Mastra` application class, which this repository does not create; a module-loading trace showed the telemetry module is not loaded when only `Agent` is imported. If you build a full Mastra app, set the variable if you want it off.

## Step limit

`maxSteps` on `generate`. See the first friction point and the [results](../README.md#results).

## Links

- [mastra-ai/mastra](https://github.com/mastra-ai/mastra)
- [Documentation](https://mastra.ai/docs)
