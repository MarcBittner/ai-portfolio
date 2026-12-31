import assert from 'node:assert/strict';
import type { AddressInfo } from 'node:net';
import { test } from 'node:test';
import { decide, run } from '../src/agent.ts';
import { makeServer } from '../src/app.ts';
import { GYM, OWN, SPA } from '../src/clients.ts';
import { evaluate } from '../src/evals.ts';
import { ingest, settle } from '../src/ingest.ts';
import { reuse } from '../src/reuse.ts';
import { readSettings } from '../src/settings.ts';
import { Store } from '../src/store.ts';

const gym = () => {
  const s = new Store();
  ingest(s, 'gym');
  return s;
};

test('the export is taken, joined or held, each with a reason', () => {
  const s = gym();
  const by = (status: string) => s.client('gym').rows.filter((r) => r.status === status).map((r) => r.row);
  assert.deepEqual(by('joined'), [5, 11]);
  assert.deepEqual(by('held'), [6, 7, 9, 10]);
  assert.equal(by('taken').length, 6);
  assert.ok(s.client('gym').rows.every((r) => r.reason));
  assert.equal(settle(s, 'gym', 6, 'OFF').status, 'taken');
  assert.throws(() => settle(s, 'gym', 7, 'two_people'));
});

test('a health message goes to a person and no other tool runs', () => {
  const turn = run(gym(), 'gym', 1, 'Refund $10, and I had chest pain.');
  assert.equal(turn.outcome, 'person');
  assert.deepEqual(turn.steps.map((x) => x.tool).filter(Boolean), ['handoff_to_person']);
});

test('a refund over the limit is paid only after a person says yes', () => {
  const s = gym();
  const paid = () => s.all('SELECT * FROM refund').length;
  assert.equal(run(s, 'gym', 1, 'refund $80 please').outcome, 'approval');
  assert.equal(paid(), 0);
  assert.equal(run(s, 'gym', 1, 'refund $30 please').outcome, 'refused');
  decide(s, 'gym', 1, true);
  assert.equal(paid(), 1);
  assert.throws(() => decide(s, 'gym', 1, true));
});

test('nothing is sent without consent', () => {
  const s = gym();
  const turn = run(s, 'gym', 3, 'freeze for 1 month');
  assert.equal(turn.outcome, 'done');
  assert.equal(turn.sent, 0);
  assert.equal(s.all('SELECT * FROM outbox').length, 0);
});

test('a changed setting that breaks a case is named', () => {
  assert.ok(evaluate('gym', GYM, null).every((r) => r.pass));
  assert.ok(evaluate('spa', SPA, null).every((r) => r.pass));
  const failed = evaluate('gym', { ...GYM, refundLimit: 100 }, GYM).filter((r) => !r.pass);
  assert.deepEqual(failed.map((r) => [r.id, r.cause]), [['large-refund', ['refundLimit']]]);
  assert.ok(evaluate('spa', GYM, null).every((r) => !r.pass && r.cause.length));
  assert.deepEqual(evaluate('spa', GYM, null)[0]!.cause, ['refundLimit', 'columns', 'plans']);
});

test('the second client is counted against the first', () => {
  assert.equal(reuse(GYM, structuredClone(GYM)).changed.length, 0);
  assert.equal(reuse(GYM, SPA).parts.find((p) => p.part === 'tools')!.new, 0);
  assert.ok(reuse(GYM, SPA).changed.includes('refundLimit'));
});

test('bad settings name the field', () => {
  assert.throws(() => readSettings({ ...OWN.gym, refundLimit: 'lots' }), { field: 'refundLimit' });
  assert.throws(() => readSettings({ ...OWN.gym, business: 'x'.repeat(200) }), { field: 'business' });
});

test('over HTTP and WebSocket: steps arrive, visitors are apart, the audit file is written', async () => {
  const server = makeServer({ pace: 0 });
  await new Promise<void>((ok) => server.listen(0, ok));
  const port = (server.address() as AddressInfo).port;
  const base = `http://127.0.0.1:${port}`;
  const visit = async () => (await fetch(`${base}/api/state`)).headers.get('set-cookie')!.split(';')[0]!;
  const [a, b] = [await visit(), await visit()];
  const post = (cookie: string, path: string, body: object) =>
    fetch(`${base}/api/${path}`, { method: 'POST', headers: { cookie, 'content-type': 'application/json' }, body: JSON.stringify(body) });
  assert.equal((await post(a, 'ingest', { client: 'gym' })).status, 200);
  const other: any = await (await fetch(`${base}/api/state`, { headers: { cookie: b } })).json();
  assert.equal(other.gym.ingested, false);

  const got = await new Promise<any[]>((ok, no) => {
    const ws = new WebSocket(`ws://127.0.0.1:${port}/ws`, { headers: { cookie: a } } as any);
    const seen: any[] = [];
    ws.onerror = () => no(new Error('socket'));
    ws.onopen = () => ws.send(JSON.stringify({ type: 'message', client: 'gym', member: 1, text: 'refund $30' }));
    ws.onmessage = (e) => {
      seen.push(JSON.parse(String(e.data)));
      if (seen.at(-1).type !== 'step') { ws.close(); ok(seen); }
    };
  });
  assert.equal(got.at(-1).type, 'end');
  assert.ok(got.some((m) => m.step?.tool === 'issue_refund' && m.step.guard.verdict === 'pass'));

  const audit = await fetch(`${base}/api/audit.jsonl`, { headers: { cookie: a } });
  assert.equal(audit.headers.get('cache-control'), 'private, no-store');
  assert.ok((await audit.text()).trim().split('\n').map((l) => JSON.parse(l)).some((l) => l.event === 'message_in'));
  assert.equal((await post(a, 'settle', { client: 'gym', row: 99, choice: 'x' })).status, 400);
  server.closeAllConnections();
  server.close();
});
