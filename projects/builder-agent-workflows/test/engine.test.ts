import 'reflect-metadata';
import { strict as assert } from 'node:assert';
import { test } from 'node:test';
import { NestFactory } from '@nestjs/core';
import { AppModule } from '../src/app.module';
import { Engine, Fault } from '../src/engine';
import { WORKFLOWS } from '../src/workflows';

const engine = () => new Engine(WORKFLOWS, { sleep: async () => {} });

async function run(e: Engine, workflow: string, fault: Fault, key = `${workflow}-${fault}`) {
  const { run } = e.submit(workflow, 'deposits-api', fault, key);
  await e.settled(run.id);
  return run;
}

test('stops before the risky step until approved, then finishes', async () => {
  const e = engine();
  const r = await run(e, 'speed-up-ci', 'none');
  assert.equal(r.state, 'needs-approval');
  assert.equal(r.steps.find((s) => s.id === 'merge')!.state, 'needs-approval');
  e.approve(r.id, true);
  await e.settled(r.id);
  assert.equal(r.state, 'succeeded');
  assert.equal(r.data.beforeMinutes, 47);
  assert.equal(r.data.afterMinutes, 25);
});

test('retries timeouts and counts them', async () => {
  const e = engine();
  const r = await run(e, 'canary-release', 'flaky');
  assert.equal(r.state, 'needs-approval');
  assert.equal(r.steps.find((s) => s.id === 'canary')!.attempts, 3);
  assert.equal(e.metrics().retries, 4);
});

test('an outage dead-letters; replay resumes without repeating finished steps', async () => {
  const e = engine();
  const r = await run(e, 'canary-release', 'outage');
  assert.equal(r.state, 'dead-letter');
  assert.equal(r.steps.find((s) => s.id === 'test')!.attempts, 4);
  e.replay(r.id);
  await e.settled(r.id);
  assert.equal(r.state, 'needs-approval');
  assert.equal(r.steps.find((s) => s.id === 'build')!.attempts, 1);
});

test('a bad change is rolled back and never promoted', async () => {
  const r = await run(engine(), 'canary-release', 'bad-change');
  assert.equal(r.state, 'rolled-back');
  assert.equal(r.steps.find((s) => s.id === 'promote')!.state, 'skipped');
  assert.throws(() => engine().approve('run-9', true));
});

test('rejecting closes the run without merging', async () => {
  const e = engine();
  const r = await run(e, 'speed-up-ci', 'none');
  e.approve(r.id, false);
  assert.equal(r.state, 'rejected');
  assert.equal(r.steps.find((s) => s.id === 'merge')!.state, 'skipped');
  assert.throws(() => e.approve(r.id, true), /not waiting/);
});

test('the same request key never starts a second run', async () => {
  const e = engine();
  const first = await run(e, 'speed-up-ci', 'none', 'k1');
  const again = e.submit('speed-up-ci', 'deposits-api', 'none', 'k1');
  assert.equal(again.duplicate, true);
  assert.equal(again.run.id, first.id);
  assert.equal(e.metrics().runs, 1);
});

test('HTTP API serves sample runs and rejects bad input', async () => {
  const app = await NestFactory.create(AppModule, { logger: false });
  await app.listen(0);
  const base = await app.getUrl().then((u) => u.replace('[::1]', 'localhost'));
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    const body = (await (await fetch(`${base}/api/runs`)).json()) as { runs: { state: string }[] };
    assert.deepEqual(body.runs.map((r) => r.state), ['needs-approval', 'dead-letter', 'succeeded']);
    const bad = await fetch(`${base}/api/runs`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ workflow: 'speed-up-ci', service: 'nope', key: 'x' }),
    });
    assert.equal(bad.status, 400);
    assert.equal((await fetch(`${base}/api/reset`, { method: 'POST' })).status, 201);
  } finally {
    await app.close();
  }
});
