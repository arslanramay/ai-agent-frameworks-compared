// Research assistant with the Vercel AI SDK's ToolLoopAgent and the OpenAI-compatible provider.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { createOpenAICompatible } from '@ai-sdk/openai-compatible';
import { Output, ToolLoopAgent, isStepCount, tool } from 'ai';
import { z } from 'zod';
import type { ResearchResult } from '../../research_task/testing.ts';
import { calculator, searchDocs } from '../../research_task/tools.ts';

const ResearchAnswer = z.object({
  answer: z.string().describe('Short answer to the question.'),
  sources: z.array(z.string()).describe('Note file names the answer relies on.'),
});

const instructions = readFileSync(join(import.meta.dirname, '..', '..', 'research_task', 'instructions.md'), 'utf8');

function buildAgent() {
  // Read on every call, not at import time, so tests can point the agent at a fake server on any port.
  const env = process.env;
  const provider = createOpenAICompatible({
    name: 'research',
    baseURL: env.LLM_BASE_URL ?? 'http://127.0.0.1:8101/v1',
    apiKey: env.LLM_API_KEY ?? 'not-needed',
    // Without this flag the provider sends response_format json_object without the schema, and warns.
    supportsStructuredOutputs: true,
  });
  return new ToolLoopAgent({
    model: provider.chatModel(env.LLM_MODEL ?? 'fake-research-model'),
    instructions: instructions.trim(),
    tools: {
      calculator: tool({
        description: "Evaluate an arithmetic expression such as '1.84 * 24 * 30'.",
        inputSchema: z.object({ expression: z.string() }),
        execute: async ({ expression }) => calculator(expression),
      }),
      search_docs: tool({
        description: "Search the team's notes by keyword and return matching excerpts with their file names.",
        inputSchema: z.object({ query: z.string() }),
        execute: async ({ query }) => searchDocs(query),
      }),
    },
    output: Output.object({ schema: ResearchAnswer }),
    stopWhen: isStepCount(Number(env.AGENT_MAX_STEPS ?? 8)),
    temperature: 0,
  });
}

export async function run(question: string): Promise<ResearchResult> {
  const result = await buildAgent().generate({ prompt: question });
  const steps = result.steps.flatMap((step) =>
    step.toolCalls.map((call) => ({
      tool: call.toolName,
      args: call.input as Record<string, unknown>,
      output: String(step.toolResults.find((r) => r.toolCallId === call.toolCallId)?.output ?? ''),
    })),
  );
  return { ...result.output, steps };
}

if (import.meta.main) {
  console.log(await run(process.argv.slice(2).join(' ') || 'What is 17.5% of 2,340?'));
}
