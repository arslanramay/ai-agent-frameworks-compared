// Research assistant with Mastra: an Agent with two tools, pointed at any OpenAI-compatible server.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { Agent } from '@mastra/core/agent';
import { createTool } from '@mastra/core/tools';
import { z } from 'zod';
import type { ResearchResult } from '../../research_task/testing.ts';
import { calculator, searchDocs } from '../../research_task/tools.ts';

const ResearchAnswer = z.object({
  answer: z.string().describe('Short answer to the question.'),
  sources: z.array(z.string()).describe('Note file names the answer relies on.'),
});

const instructions = readFileSync(join(import.meta.dirname, '..', '..', 'research_task', 'instructions.md'), 'utf8');

const calculatorTool = createTool({
  id: 'calculator',
  description: "Evaluate an arithmetic expression such as '1.84 * 24 * 30'.",
  inputSchema: z.object({ expression: z.string() }),
  execute: async ({ expression }) => calculator(expression),
});

const searchDocsTool = createTool({
  id: 'search_docs',
  description: "Search the team's notes by keyword and return matching excerpts with their file names.",
  inputSchema: z.object({ query: z.string() }),
  execute: async ({ query }) => searchDocs(query),
});

function buildAgent() {
  // Read on every call, not at import time, so tests can point the agent at a fake server on any port.
  const env = process.env;
  return new Agent({
    id: 'research-assistant',
    name: 'Research assistant',
    instructions: instructions.trim(),
    // Mastra's model router accepts a URL for any OpenAI-compatible server, no extra provider package needed.
    model: {
      providerId: 'research',
      modelId: env.LLM_MODEL ?? 'fake-research-model',
      url: env.LLM_BASE_URL ?? 'http://127.0.0.1:8101/v1',
      apiKey: env.LLM_API_KEY ?? 'not-needed',
    },
    tools: { calculator: calculatorTool, search_docs: searchDocsTool },
  });
}

export async function run(question: string): Promise<ResearchResult> {
  const result = await buildAgent().generate(question, {
    structuredOutput: { schema: ResearchAnswer },
    maxSteps: Number(process.env.AGENT_MAX_STEPS ?? 8),
    modelSettings: { temperature: 0 },
  });
  // At maxSteps Mastra resolves without an error and leaves result.object undefined; fail loudly instead.
  if (!result.object) throw new Error(`no structured answer after ${result.steps.length} steps`);
  // Mastra returns tool calls and results as stream chunks; the data sits under .payload.
  const outputs = new Map(result.toolResults.map((r) => [r.payload.toolCallId, String(r.payload.result)]));
  const steps = result.toolCalls.map((call) => ({
    tool: call.payload.toolName,
    args: call.payload.args as Record<string, unknown>,
    output: outputs.get(call.payload.toolCallId) ?? '',
  }));
  return { ...result.object, steps };
}

if (import.meta.main) {
  console.log(await run(process.argv.slice(2).join(' ') || 'What is 17.5% of 2,340?'));
}
