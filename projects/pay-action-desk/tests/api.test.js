import assert from 'node:assert/strict';
import { after, before, beforeEach, test } from 'node:test';
import { createHandler } from '../src/api.js';
import { openDb } from '../src/db.js';
import { impact } from '../src/pay.js';
import { seed } from '../src/seed.js';

const TODAY = '2030-03-18';
let db;
let handler;

async function call(method, path, { token, body } = {}) {
  const result = await handler({
    requestContext: { http: { method } },
    rawPath: path,
    headers: token ? { authorization: `Bearer ${token}` } : {},
    body: body && JSON.stringify(body),
  });
  return { status: result.statusCode, data: JSON.parse(result.body) };
}

const signIn = async (role) => (await call('POST', '/api/session', { body: { role } })).data.token;
const find = async (token, id) => (await call('GET', '/api/actions', { token })).data.actions.find((a) => a.id === id);
const act = async (token, id, verb, extra = {}) =>
  call('POST', `/api/actions/${id}/${verb}`, { token, body: { version: (await find(token, id)).version, ...extra } });

before(async () => {
  db = await openDb();
  handler = createHandler({ db, today: () => TODAY });
});
beforeEach(() => seed(db, TODAY));
after(() => db.close());

test('back pay uses 30-day months and splits from the current period', () => {
  const change = { oldCents: 300000, newCents: 330000 };
  assert.deepEqual(impact({ ...change, effective: '2030-02-16' }, '2030-03-01'), {
    monthlyCents: 30000, backDays: 15, backCents: 15000, currentDays: 30, currentCents: 30000, dueCents: 45000,
  });
  assert.equal(impact({ ...change, effective: '2030-03-16' }, '2030-03-01').currentCents, 15000);
  assert.equal(impact({ ...change, effective: '2030-03-31' }, '2030-03-01').currentDays, 1);
  assert.equal(impact({ ...change, effective: '2030-04-01' }, '2030-03-01').dueCents, 0);
});

test('requests without a valid token are refused', async () => {
  assert.equal((await call('GET', '/api/actions')).status, 401);
  const token = await signIn('clerk');
  assert.equal((await call('GET', '/api/actions', { token: `${token}x` })).status, 401);
});

test('submit needs the supporting document, then an approver decides', async () => {
  const clerk = await signIn('clerk');
  const approver = await signIn('approver');
  assert.equal((await act(clerk, 'PA-1003', 'submit')).status, 422);
  assert.equal((await act(clerk, 'PA-1003', 'document')).status, 200);
  assert.equal((await act(clerk, 'PA-1003', 'submit')).data.status, 'submitted');
  assert.equal((await act(clerk, 'PA-1003', 'approve')).status, 403);
  assert.equal((await act(approver, 'PA-1003', 'approve')).data.status, 'approved');
});

test('an approver cannot approve their own submission', async () => {
  const approver = await signIn('approver');
  assert.equal((await act(approver, 'PA-1004', 'approve')).status, 403);
  assert.equal((await find(approver, 'PA-1004')).status, 'submitted');
});

test('a stale version is rejected instead of overwriting', async () => {
  const approver = await signIn('approver');
  const { version } = await find(approver, 'PA-1001');
  await act(approver, 'PA-1001', 'approve');
  const late = await call('POST', '/api/actions/PA-1001/return', { token: approver, body: { version, reason: 'late' } });
  assert.equal(late.status, 409);
});

test('the pay run posts approved actions once and updates the pay record', async () => {
  const payroll = await signIn('payroll');
  const due = (await find(payroll, 'PA-1006')).impact.dueCents;
  const first = (await call('POST', '/api/pay-run', { token: payroll })).data;
  assert.deepEqual([first.count, first.totalCents, first.repeated], [1, due, false]);
  const second = (await call('POST', '/api/pay-run', { token: payroll })).data;
  assert.deepEqual([second.count, second.totalCents, second.repeated], [1, due, true]);
  const members = (await call('GET', '/api/members', { token: payroll })).data;
  assert.equal(members.find((m) => m.id === 'M-2078').current.special, 37500);
});

test('a failed pay run leaves the period open', async () => {
  const payroll = await signIn('payroll');
  await db.query("UPDATE actions SET status = 'submitted' WHERE id = 'PA-1006'");
  assert.equal((await call('POST', '/api/pay-run', { token: payroll })).status, 409);
  await db.query("UPDATE actions SET status = 'approved' WHERE id = 'PA-1006'");
  assert.equal((await call('POST', '/api/pay-run', { token: payroll })).data.repeated, false);
});

test('new actions are validated and only one stays open per pay item', async () => {
  const clerk = await signIn('clerk');
  const body = { memberId: 'M-2102', type: 'housing', newCents: 172000, effective: '2030-02-16' };
  assert.equal((await call('POST', '/api/actions', { token: clerk, body: { ...body, effective: '2030-02-30' } })).status, 422);
  assert.equal((await call('POST', '/api/actions', { token: clerk, body: { ...body, type: 'toString' } })).status, 422);
  const created = await call('POST', '/api/actions', { token: clerk, body });
  assert.equal(created.data.id, 'PA-1007');
  assert.equal(created.data.impact.backCents, 8000);
  assert.equal((await call('POST', '/api/actions', { token: clerk, body })).status, 409);
});
