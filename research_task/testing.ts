// The TypeScript side of research_task/testing.py: the same golden cases and the same checks,
// run against the Python fake LLM server in a child process.
import assert from 'node:assert/strict';
import { type ChildProcess, spawn, spawnSync } from 'node:child_process';
import { createServer } from 'node:net';
import { join } from 'node:path';
import { calculator, searchDocs } from './tools.ts';

const REPO_ROOT = join(import.meta.dirname, '..');
const PYTHON = process.env.PYTHON ?? 'python3';

export interface Step {
  tool: string;
  args: Record<string, unknown>;
  output: string;
}

export interface ResearchResult {
  answer: string;
  sources: string[];
  steps: Step[];
}

export interface GoldenCase {
  id: string;
  question: string;
  steps: { tool: string; args: Record<string, unknown> }[];
  expected_sources: string[];
  answer_must_contain: string[];
  expected_outputs: Record<string, string>;
}

function python(code: string, ...args: string[]): string {
  const out = spawnSync(PYTHON, ['-c', code, ...args], { cwd: REPO_ROOT, encoding: 'utf8' });
  if (out.status !== 0) throw new Error(out.stderr);
  return out.stdout;
}

// The cases are defined once, in research_task/golden.py.
export const GOLDEN: GoldenCase[] = JSON.parse(
  python(
    'import dataclasses, json; from research_task.golden import GOLDEN; ' +
      'print(json.dumps([dataclasses.asdict(c) for c in GOLDEN]))',
  ),
);

async function freePort(start = 8101): Promise<number> {
  for (let port = start; port < start + 200; port++) {
    const free = await new Promise<boolean>((resolve) => {
      const probe = createServer().once('error', () => resolve(false));
      probe.listen(port, '127.0.0.1', () => probe.close(() => resolve(true)));
    });
    if (free) return port;
  }
  throw new Error('no free port');
}

export interface FakeServer {
  baseUrl: string;
  // Every URL fetched while the server ran. Only covers fetch(), which is what both SDKs use.
  fetchedUrls: string[];
  requests(): Promise<Record<string, any>[]>;
  stop(): void;
}

export async function startFakeServer(): Promise<FakeServer> {
  const port = await freePort();
  const child: ChildProcess = spawn(PYTHON, ['-m', 'research_task.fake_llm', '--port', String(port)], {
    cwd: REPO_ROOT,
    stdio: 'ignore',
  });
  const baseUrl = `http://127.0.0.1:${port}/v1`;
  const realFetch = globalThis.fetch;
  for (let attempt = 0; ; attempt++) {
    try {
      if ((await realFetch(`${baseUrl}/models`)).ok) break;
    } catch {
      if (attempt > 50) throw new Error('fake LLM server did not start');
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
  }
  Object.assign(process.env, { LLM_BASE_URL: baseUrl, LLM_API_KEY: 'not-needed', LLM_MODEL: 'fake-research-model' });
  const fetchedUrls: string[] = [];
  globalThis.fetch = (input, init) => {
    fetchedUrls.push(input instanceof Request ? input.url : String(input));
    return realFetch(input, init);
  };
  return {
    baseUrl,
    fetchedUrls,
    requests: async () => (await (await realFetch(`http://127.0.0.1:${port}/_debug/requests`)).json()).requests,
    stop: () => {
      globalThis.fetch = realFetch;
      child.kill();
    },
  };
}

export function checkResult(result: ResearchResult, golden: GoldenCase): void {
  assert.ok(result.answer, 'answer must be a non-empty string');
  for (const fragment of golden.answer_must_contain) assert.ok(result.answer.includes(fragment), result.answer);
  assert.deepEqual(result.sources, golden.expected_sources);
  assert.deepEqual(
    result.steps.map((s) => ({ tool: s.tool, args: s.args })),
    golden.steps,
  );
  for (const [index, output] of Object.entries(golden.expected_outputs)) {
    assert.equal(result.steps[Number(index)].output.trim(), output);
  }
}

export function checkAdvertisedTools(requests: Record<string, any>[]): void {
  assert.ok(requests.length > 0, 'the framework never called the model');
  const wanted: Record<string, string> = { calculator: 'expression', search_docs: 'query' };
  const seen = new Map<string, any>();
  for (const body of requests) {
    for (const t of body.tools ?? []) if (!seen.has(t.function?.name)) seen.set(t.function?.name, t.function?.parameters);
  }
  for (const [name, argument] of Object.entries(wanted)) {
    const params = seen.get(name);
    assert.ok(params, `tool ${name} was never offered to the model`);
    assert.ok(argument in (params.properties ?? {}), `${name} schema lacks ${argument}`);
    assert.ok((params.required ?? []).includes(argument), `${name} schema does not require ${argument}`);
  }
}

// The TypeScript tools are a port; they must agree with the Python originals on every golden input.
export function checkToolParity(): void {
  const inputs: [string, string][] = [
    ['calculator', '2340 * 0.175'],
    ['calculator', '1.84 * 24 * 30'],
    ['calculator', '-2**2'],
    ['calculator', '7 % -3'],
    ['calculator', '2,340 / 3'],
    ['calculator', '1/0'],
    ['calculator', '9**999'],
    ...GOLDEN.flatMap((g) =>
      g.steps.filter((s) => s.tool === 'search_docs').map((s): [string, string] => ['search_docs', String(s.args.query)]),
    ),
    ['search_docs', 'rate limit 429 retry'],
    ['search_docs', 'deploy rollback friday'],
  ];
  const expected: string[] = JSON.parse(
    python(
      'import json, sys; from research_task.tools import calculator, search_docs; ' +
        'print(json.dumps([calculator(a) if t == "calculator" else search_docs(a) for t, a in json.loads(sys.argv[1])]))',
      JSON.stringify(inputs),
    ),
  );
  const actual = inputs.map(([tool, arg]) => (tool === 'calculator' ? calculator(arg) : searchDocs(arg)));
  assert.deepEqual(actual, expected);
}
