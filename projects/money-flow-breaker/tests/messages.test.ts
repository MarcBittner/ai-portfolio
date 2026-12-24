import { randomUUID } from 'node:crypto';
import { BadSignature, Brokerage, choose, Connections, databaseUrl, give, PaymentCompany, receive, SAFE_VERSION, sign, STUDENT, verify, work } from 'gift-flow';
import type { CompanyEvent, Context } from 'gift-flow';
import { plainProcess } from 'money-flow-breaker';
import { afterAll, beforeEach, describe, expect, test } from 'vitest';

const connections = new Connections(databaseUrl());
const { db } = connections.take();
const runs: string[] = [];
afterAll(async () => {
  await db.run.deleteMany({ where: { id: { in: runs } } });
  await connections.close();
});

let now: Date;
let ctx: Context;
let events: CompanyEvent[];
beforeEach(async () => {
  now = new Date('2027-03-12T16:00:00Z');
  events = [];
  const runId = randomUUID();
  runs.push(runId);
  await db.run.create({ data: { id: runId, caseId: 'test', guards: SAFE_VERSION } });
  const world = { now: () => now, refusesLater: () => false, send: (m: { payload: unknown }) => void events.push(m.payload as CompanyEvent) };
  const process = { ...plainProcess('test'), now: () => now };
  ctx = { db, runId, guards: SAFE_VERSION, process, payments: new PaymentCompany(world), broker: new Brokerage(world), secret: 'secret' };
});
const deliver = (event: CompanyEvent) => receive(ctx, JSON.stringify(event), sign('secret', JSON.stringify(event), now));
const pass = async (minutes: number) => void (now = new Date(now.getTime() + minutes * 60_000));

describe('signature over the raw body', () => {
  const at = new Date('2027-03-01T12:00:00Z');
  const body = '{"id":"evt-1"}';
  test('a right one is taken for five minutes', () => {
    const header = sign('secret', body, at);
    expect(() => verify('secret', body, header, new Date('2027-03-01T12:05:00Z'))).not.toThrow();
    expect(() => verify('secret', body, header, new Date('2027-03-01T12:05:01Z'))).toThrow('too old');
  });
  test('a changed body, another secret and a missing header are refused', () => {
    const header = sign('secret', body, at);
    expect(() => verify('secret', '{"id": "evt-1"}', header, at)).toThrow(BadSignature);
    expect(() => verify('other', body, header, at)).toThrow(BadSignature);
    expect(() => verify('secret', body, '', at)).toThrow(BadSignature);
  });
  test('a refused message changes nothing', async () => {
    await give(ctx, STUDENT);
    await work(ctx);
    const event = JSON.stringify(events[0]);
    await expect(receive(ctx, event, sign('wrong', event, now))).rejects.toThrow('wrong signature');
    expect(await db.entry.count({ where: { runId: ctx.runId } })).toBe(0);
    expect(await db.message.count({ where: { runId: ctx.runId } })).toBe(0);
  });
});

test('the same message twice is posted once', async () => {
  await give(ctx, STUDENT);
  await work(ctx);
  expect(await deliver(events[0]!)).toBe(true);
  expect(await deliver(events[0]!)).toBe(true);
  expect(await db.entry.count({ where: { runId: ctx.runId } })).toBe(2);
  expect(await db.job.count({ where: { runId: ctx.runId, kind: 'buy' } })).toBe(1);
});

test('an old status after a new one changes nothing', async () => {
  await give(ctx, STUDENT);
  await work(ctx);
  await deliver(events[0]!);
  await work(ctx);
  await pass(60);
  await deliver(events.find((e) => e.type === 'move.executed')!);
  expect(await choose(ctx, { formKey: 'c', into: 'account' })).toBe(true);
  await work(ctx);
  const status = async () => (await db.gift.findFirstOrThrow({ where: { runId: ctx.runId } })).accountStatus;
  await deliver(events.find((e) => e.type === 'account.active')!);
  expect(await status()).toBe('active');
  await deliver(events.find((e) => e.type === 'account.approved')!);
  await deliver(events.find((e) => e.type === 'account.submitted')!);
  expect(await status()).toBe('active');
});

test('a dispute that arrives before the payment is sent back, and works when it comes again', async () => {
  await give(ctx, STUDENT);
  await work(ctx);
  const dispute: CompanyEvent = { ...events[0]!, id: 'evt-dispute', type: 'charge.disputed' };
  expect(await deliver(dispute)).toBe(false);
  await deliver(events[0]!);
  expect(await deliver(dispute)).toBe(true);
  const lines = await db.entry.findMany({ where: { runId: ctx.runId }, orderBy: { seq: 'asc' } });
  expect(lines.map((l) => [l.account, l.cents])).toEqual([['donor', -100000], ['our pot', 100000], ['our pot', -100000], ['donor', 100000]]);
  expect(lines[2]!.reverses).toBe(lines[0]!.movement);
});

test('PostgreSQL refuses to change an entry', async () => {
  await give(ctx, STUDENT);
  await work(ctx);
  await deliver(events[0]!);
  await expect(db.entry.updateMany({ where: { runId: ctx.runId }, data: { cents: 1 } })).rejects.toThrow(/never changed/);
});

test('eight workers at the same moment: one takes the job', async () => {
  await give(ctx, STUDENT);
  const others = Array.from({ length: 8 }, () => connections.take());
  const took = await Promise.all(others.map((c, i) => work({ ...ctx, db: c.db, process: { ...ctx.process, id: `w${i}` } })));
  others.forEach((c) => c.giveBack());
  expect(took.filter(Boolean)).toHaveLength(1);
  expect((ctx.payments as PaymentCompany).list()).toHaveLength(1);
});
