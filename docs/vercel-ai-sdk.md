# Vercel AI SDK

Tested with `ai` 7.0.184, `@ai-sdk/openai-compatible` 3.0.96 and `zod` 4.6.7 on Node 24. Code: [frameworks/typescript_ai_sdk/agent.ts](../frameworks/typescript_ai_sdk/agent.ts).

## Mental model

The AI SDK is a provider-agnostic TypeScript toolkit. `generateText` and `streamText` are the core calls; `ToolLoopAgent` wraps them with tools, instructions, an output spec and a stop condition, and runs the tool loop for you. If you know React hooks, think of it as a small library you call, not a framework that calls you.

## The code pattern

```ts
const provider = createOpenAICompatible({ name: 'research', baseURL, apiKey, supportsStructuredOutputs: true });
const agent = new ToolLoopAgent({
  model: provider.chatModel(model),
  instructions,
  tools: {
    calculator: tool({ description, inputSchema: z.object({ expression: z.string() }), execute: async ({ expression }) => calculator(expression) }),
    search_docs: tool({ ... }),
  },
  output: Output.object({ schema: ResearchAnswer }),
  stopWhen: isStepCount(8),
});
const result = await agent.generate({ prompt: question });
```

`result.output` is the typed answer; `result.steps[].toolCalls` and `.toolResults` hold the steps.

## What it sent

Tools plus a JSON schema `response_format` on every request; one call per step plus the final answer.

## Strengths seen here

- The smallest install and the fastest import of everything measured, Python included.
- Zod schemas give both the runtime validation and the TypeScript types.
- The package ships its documentation inside `node_modules/ai/docs`, which made checking the version-7 API offline easy.

## Friction

- **Model strings go to Vercel's gateway by default.** The README says a plain model string such as `'openai/...'` uses the Vercel AI Gateway. To reach your own server, use a provider package; here `@ai-sdk/openai-compatible`.
- **Structured outputs are opt-in for compatible providers.** Without `supportsStructuredOutputs: true`, the provider sent `response_format: {"type": "json_object"}` without the schema and logged a warning that JSON schema output needs that flag.
- **The step limit shows up as a missing output.** With `isStepCount(2)` on a question needing three calls, the run ended in `NoOutputGeneratedError` ("No output generated."), an error that does not mention the step limit.
- **APIs move between majors.** The bundled docs include migration guides for versions 6 and 7; code written against older examples may need changes (for example, `isStepCount` is also exported under the older name `stepCountIs`).

## Step limit

`stopWhen: isStepCount(n)`. See the [results](../README.md#results) for the outcome.

## Links

- [vercel/ai](https://github.com/vercel/ai)
- [Documentation](https://ai-sdk.dev/docs) and [OpenAI-compatible providers](https://ai-sdk.dev/providers/openai-compatible-providers)
