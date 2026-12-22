import { randomUUID } from 'node:crypto';
import { MongoClient, type Db } from 'mongodb';
import request from 'supertest';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { createApp } from '../server/app';
import { Service } from '../server/service';

let client: MongoClient;
let db: Db;
let app: ReturnType<typeof createApp>;

beforeAll(async () => {
  client = new MongoClient(process.env.MONGO_URL ?? 'mongodb://127.0.0.1:27017', { serverSelectionTimeoutMS: 5000 });
  await client.connect();
  db = client.db(`rrd_t_${randomUUID().replace(/-/g, '').slice(0, 12)}`);
  const svc = new Service(db);
  await svc.init();
  app = createApp(svc, { webDir: '/nonexistent' });
});

afterAll(async () => {
  await db.dropDatabase();
  await client.close();
});

const newSid = () => `t-${randomUUID()}`;
const get = (sid: string, path: string) => request(app).get(path).set('x-session', sid);
const post = (sid: string, path: string, body: object = {}) => request(app).post(path).set('x-session', sid).send(body);

describe('boot', () => {
  it('health answers 200 and the API wants a session', async () => {
    expect((await request(app).get('/health')).status).toBe(200);
    expect((await request(app).get('/api/state')).status).toBe(400);
  });

  it('seeds 5 rules, opening balances and a matching exchange', async () => {
    const sid = newSid();
    const s = (await get(sid, '/api/state')).body;
    expect(s.rules.map((r: { id: string }) => r.id)).toEqual(['r-dip', 'r-tp', 'r-dca', 'r-stop', 'r-reb']);
    expect(s.ledger).toHaveLength(3);
    expect(s.reconcile.unmatched).toEqual([]);
    expect(s.reconcile.accounts.every((a: { status: string }) => a.status === 'match')).toBe(true);
  });
});

describe('rules in MongoDB', () => {
  const good = { name: 'Weekly DCA', asset: 'NMB', condition: { kind: 'interval', everyCandles: 48 }, action: { side: 'buy', amount: 100 } };

  it('rejects an invalid rule and saves a valid one', async () => {
    const sid = newSid();
    const bad = await post(sid, '/api/rules', { ...good, condition: { kind: 'price_change', direction: 'drop', windowCandles: 6, thresholdPct: 0 } });
    expect(bad.status).toBe(422);
    expect(bad.body.errors.length).toBeGreaterThan(0);
    expect((await get(sid, '/api/rules')).body.rules).toHaveLength(5);

    const ok = await post(sid, '/api/rules', good);
    expect(ok.status).toBe(201);
    expect(await db.collection('rules').countDocuments({ sid, id: ok.body.id })).toBe(1);
    expect((await get(sid, '/api/rules')).body.rules).toHaveLength(6);

    const off = await request(app).patch(`/api/rules/${ok.body.id}`).set('x-session', sid).send({ enabled: false });
    expect(off.body.enabled).toBe(false);
  });
});

describe('one firing, one order', () => {
  it('a duplicate trigger yields one order with the same key and id', async () => {
    const sid = newSid();
    const first = await post(sid, '/api/rules/r-dca/fire');
    expect(first.body.deduped).toBe(false);
    expect(first.body.order.status).toBe('filled');
    const dup = await post(sid, '/api/triggers/replay');
    expect(dup.body.deduped).toBe(true);
    expect(dup.body.order.id).toBe(first.body.order.id);
    expect(dup.body.order.key).toBe(first.body.order.key);
    expect((await get(sid, '/api/orders')).body.orders).toHaveLength(1);
    expect(await db.collection('exchange_orders').countDocuments({ sid })).toBe(1);
    expect(await db.collection('ledger').countDocuments({ sid, kind: 'fill' })).toBe(2);
  });

  it('a timeout retries with backoff and then fills, still one exchange order', async () => {
    const sid = newSid();
    const r = await post(sid, '/api/rules/r-dca/fire', { mode: 'timeout' });
    const o = r.body.order;
    expect(o.status).toBe('filled');
    expect(o.attempts).toHaveLength(2);
    expect(o.attempts[0]).toMatchObject({ outcome: 'timeout', backoffMs: 500 });
    expect(o.attempts[1].outcome).toBe('filled');
    expect(await db.collection('exchange_orders').countDocuments({ sid })).toBe(1);
    expect(await db.collection('ledger').countDocuments({ sid, kind: 'fill' })).toBe(2);
  });

  it('a double reply is applied once', async () => {
    const sid = newSid();
    const r = await post(sid, '/api/rules/r-dca/fire', { mode: 'double' });
    expect(r.body.order.status).toBe('filled');
    expect(await db.collection('ledger').countDocuments({ sid, kind: 'fill' })).toBe(2);
    const s = (await get(sid, '/api/state')).body;
    expect(s.log.some((l: { msg: string }) => l.msg.includes('duplicate fill report'))).toBe(true);
    expect(s.reconcile.unmatched).toEqual([]);
  });

  it('an order the exchange cannot cover is dead-lettered with the exchange reason', async () => {
    const sid = newSid();
    const rule = await post(sid, '/api/rules', { name: 'Too big', asset: 'NMB', condition: { kind: 'interval', everyCandles: 2 }, action: { side: 'sell', amount: 5000 } });
    const r = await post(sid, `/api/rules/${rule.body.id}/fire`);
    expect(r.body.order.status).toBe('dead_letter');
    expect(r.body.order.deadLetterReason).toContain('insufficient');
  });
});

describe('dead-letter and repair', () => {
  it('the scheduled reject goes to dead-letter and Repair re-sends it once', async () => {
    const sid = newSid();
    await post(sid, '/api/rules/r-dca/fire');
    const second = await post(sid, '/api/rules/r-dca/fire');
    const o = second.body.order;
    expect(o.id).toBe('ord-0002');
    expect(o.scheduled).toBe(true);
    expect(o.status).toBe('dead_letter');
    expect(o.attempts[0].outcome).toBe('rejected');
    expect(await db.collection('exchange_orders').countDocuments({ sid })).toBe(1);

    const fixed = await post(sid, `/api/orders/${o.id}/repair`);
    expect(fixed.status).toBe(200);
    expect(fixed.body.status).toBe('filled');
    expect(fixed.body.attempts).toHaveLength(2);
    expect(await db.collection('exchange_orders').countDocuments({ sid })).toBe(2);
    expect(await db.collection('ledger').countDocuments({ sid, kind: 'fill' })).toBe(4);

    const again = await post(sid, `/api/orders/${o.id}/repair`);
    expect(again.status).toBe(409);
    expect(await db.collection('exchange_orders').countDocuments({ sid })).toBe(2);
  });
});

describe('reconcile', () => {
  it('a late fill makes a mismatch and repair appends adjusting entries without editing a row', async () => {
    const sid = newSid();
    const late = await post(sid, '/api/rules/r-dca/fire', { mode: 'late' });
    expect(late.body.order.status).toBe('submitted');

    const before = (await get(sid, '/api/reconcile')).body;
    expect(before.unmatched).toHaveLength(1);
    expect(before.accounts.some((a: { status: string }) => a.status === 'mismatch')).toBe(true);

    const rowsBefore = await db.collection('ledger').find({ sid }, { projection: { _id: 0 } }).sort({ seq: 1 }).toArray();
    const fixed = await post(sid, '/api/reconcile/repair', { orderId: late.body.order.id });
    expect(fixed.status).toBe(200);
    expect(fixed.body.unmatched).toEqual([]);
    expect(fixed.body.accounts.every((a: { status: string }) => a.status === 'match')).toBe(true);

    const rowsAfter = await db.collection('ledger').find({ sid }, { projection: { _id: 0 } }).sort({ seq: 1 }).toArray();
    expect(rowsAfter).toHaveLength(rowsBefore.length + 2);
    expect(rowsAfter.slice(0, rowsBefore.length)).toEqual(rowsBefore);
    expect(rowsAfter.slice(-2).every((r) => r.kind === 'adjustment')).toBe(true);
    expect((await get(sid, `/api/orders/${late.body.order.id}`)).body).toMatchObject({ status: 'filled', reconciled: true });

    expect((await post(sid, '/api/reconcile/repair', { orderId: late.body.order.id })).status).toBe(409);
  });

  it('delivering the late fill report clears the mismatch through the normal path', async () => {
    const sid = newSid();
    const late = await post(sid, '/api/rules/r-dca/fire', { mode: 'late' });
    const done = await post(sid, `/api/orders/${late.body.order.id}/deliver-fill`);
    expect(done.body.status).toBe('filled');
    expect((await get(sid, '/api/reconcile')).body.unmatched).toEqual([]);
    expect(await db.collection('ledger').countDocuments({ sid, kind: 'adjustment' })).toBe(0);
  });
});

describe('feed, backtest, isolation, reset', () => {
  it('stepping the feed fires rules with unique keys', async () => {
    const sid = newSid();
    const step = await post(sid, '/api/feed/step', { n: 48 });
    expect(step.body.cursor).toBe(48);
    const orders = (await get(sid, '/api/orders')).body.orders as { key: string }[];
    expect(orders.length).toBeGreaterThanOrEqual(2);
    expect(new Set(orders.map((o) => o.key)).size).toBe(orders.length);
  });

  it('backtest returns rule and buy-and-hold series on the same candles', async () => {
    const sid = newSid();
    const bt = await post(sid, '/api/backtest', { ruleId: 'r-dip' });
    expect(bt.status).toBe(200);
    expect(bt.body.series).toHaveLength(720);
    expect(bt.body.series[10]).toHaveProperty('rule');
    expect(bt.body.series[10]).toHaveProperty('hold');
    expect((await post(sid, '/api/backtest', { rule: { name: 'x' } })).status).toBe(422);
  });

  it('sessions are isolated and Reset restores the seed', async () => {
    const a = newSid();
    const b = newSid();
    await post(a, '/api/rules/r-dca/fire');
    expect((await get(b, '/api/orders')).body.orders).toHaveLength(0);
    const reset = await post(a, '/api/reset');
    expect(reset.body.orders).toHaveLength(0);
    expect(reset.body.rules).toHaveLength(5);
  });
});

describe('many customers, one trigger', () => {
  it('stores each customer order once when two workers deliver the same trigger', async () => {
    const sid = newSid();
    const res = await post(sid, '/api/scale', { ruleId: 'r-dip', customers: 500 });
    expect(res.status).toBe(200);
    expect(res.body).toMatchObject({ deliveries: 1000, stored: 500, refused: 500 });
    expect(res.body.workers.A + res.body.workers.B).toBe(500);
    expect(await db.collection('scale_orders').countDocuments({ sid: sid })).toBe(500);
  });

  it('refuses an unknown size', async () => {
    expect((await post(newSid(), '/api/scale', { ruleId: 'r-dip', customers: 1000000 })).status).toBe(422);
  });
});

describe('read-only MCP tool over the run log', () => {
  it('lists tools and returns orders', async () => {
    const sid = newSid();
    await post(sid, '/api/rules/r-dca/fire');
    const rpc = (method: string, params?: object) => request(app).post('/mcp').set('x-session', sid).send({ jsonrpc: '2.0', id: 1, method, params });
    expect((await rpc('initialize')).body.result.serverInfo.name).toBe('rule-run-desk-run-log');
    const tools = (await rpc('tools/list')).body.result.tools as { name: string; annotations: { readOnlyHint: boolean } }[];
    expect(tools.map((t) => t.name)).toEqual(['list_orders', 'get_order', 'reconcile_status']);
    expect(tools.every((t) => t.annotations.readOnlyHint)).toBe(true);
    const called = (await rpc('tools/call', { name: 'list_orders', arguments: {} })).body.result;
    expect(JSON.parse(called.content[0].text)[0].id).toBe('ord-0001');
    expect((await request(app).post('/mcp').set('x-session', sid).send({ jsonrpc: '2.0', method: 'notifications/initialized' })).status).toBe(202);
  });
});
