import assert from 'node:assert/strict';
import { AddressInfo } from 'node:net';
import { after, before, test } from 'node:test';
import { server } from '../src/server';

let base = '';
before(async () => {
  delete process.env.LLM_GATEWAY_URL;
  await new Promise<void>((r) => server.listen(0, r));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(() => server.close());

const post = (p: string, b: object) => fetch(base + p, { method: 'POST', body: JSON.stringify(b) }).then((r) => r.json() as Promise<any>);

test('health and static page', async () => {
  assert.equal((await fetch(base + '/health')).status, 200);
  assert.match(await (await fetch(base + '/')).text(), /AWS posture bot/);
  assert.equal((await fetch(base + '/..%2f..%2fetc/passwd')).status, 404);
});

test('open, approve, score rises, finding is gone', async () => {
  const sid = 't1';
  const s0 = await (await fetch(`${base}/api/state?sid=${sid}`)).json();
  const id = 'KMS-001:aws_kms_key.data';
  const r = await post('/api/pr', { sid, findingId: id });
  assert.equal(r.pr.passed, true);
  assert.equal(r.note.source, 'template');
  assert.match(r.note.label, /template/);
  const d = await post('/api/decide', { sid, findingId: id, approve: true });
  assert.equal(d.mergedFinding, id);
  assert.ok(d.score > s0.score);
  assert.ok(!d.findings.some((f: { id: string }) => f.id === id));
});

test('exception finding gets a request, not a PR', async () => {
  const r = await post('/api/pr', { sid: 't2', findingId: 'S3-001:aws_s3_bucket.site' });
  assert.equal(r.refused, true);
  assert.equal(r.pr, undefined);
});

test('bad proposal is blocked and cannot be merged', async () => {
  const id = 'IAM-001:aws_iam_role_policy.ci_deployer';
  const r = await post('/api/pr', { sid: 't3', findingId: id, mode: 'broad' });
  assert.equal(r.pr.passed, false);
  const d = await fetch(base + '/api/decide', { method: 'POST', body: JSON.stringify({ sid: 't3', findingId: id, approve: true }) });
  assert.equal(d.status, 409);
});

test('model mode without a gateway opens no PR and says why', async () => {
  const r = await post('/api/pr', { sid: 't4', findingId: 'IAM-001:aws_iam_role_policy.ci_deployer', mode: 'model' });
  assert.match(r.blocked, /did not return/);
  assert.equal(r.pr, undefined);
});
