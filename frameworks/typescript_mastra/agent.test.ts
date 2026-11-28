import { after, before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import {
  type FakeServer,
  GOLDEN,
  checkAdvertisedTools,
  checkResult,
  checkToolParity,
  startFakeServer,
} from '../../research_task/testing.ts';
import { run } from './agent.ts';

let server: FakeServer;
before(async () => {
  server = await startFakeServer();
});
after(() => server.stop());

describe('golden questions', () => {
  for (const golden of GOLDEN) test(golden.id, async () => checkResult(await run(golden.question), golden));
});

test('tools offered with correct schemas', async () => checkAdvertisedTools(await server.requests()));

test('no network beyond the fake server', () => {
  assert.ok(server.fetchedUrls.length > 0);
  for (const url of server.fetchedUrls) assert.ok(url.startsWith(server.baseUrl), url);
});

test('TypeScript tools match the Python tools', () => checkToolParity());
