// TypeScript twin of scripts/probe.py:  node scripts/probe.ts FRAMEWORK_DIR OUT.json
import { writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { GOLDEN, startFakeServer } from '../research_task/testing.ts';

const [frameworkDir, outFile] = process.argv.slice(2);
const server = await startFakeServer();
const { run } = await import(resolve(frameworkDir, 'agent.ts'));
const requests: Record<string, unknown[]> = {};
let seen = 0;
let stepLimit: { outcome: string; model_calls: number } | undefined;
try {
  for (const golden of GOLDEN) {
    await run(golden.question);
    // The server keeps every request; slice off the ones from earlier questions.
    const all = await server.requests();
    requests[golden.id] = all.slice(seen);
    seen = all.length;
  }
  // Step limit: the GPU question needs three model calls; allow two and record what the implementation does.
  const golden = GOLDEN.find((g) => g.id === 'lookup_then_calculate')!;
  process.env.AGENT_MAX_STEPS = '2';
  let outcome: string;
  try {
    const result = await run(golden.question);
    outcome = result.answer ? 'returned an answer' : 'returned an empty answer';
  } catch (error) {
    outcome = `raised ${(error as Error).constructor.name}`;
  }
  const calls = (await server.requests()).length - seen;
  stepLimit = { outcome, model_calls: calls };
} finally {
  server.stop();
}
const blocked = server.fetchedUrls.filter((url) => !url.startsWith(server.baseUrl));
writeFileSync(outFile, JSON.stringify({ requests, blocked, step_limit: stepLimit }));
