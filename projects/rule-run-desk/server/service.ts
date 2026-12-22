import { createHash, randomUUID } from 'node:crypto';
import type { Collection, Db } from 'mongodb';
import { backtest } from './engine/backtest';
import { allCandles, CANDLE_COUNT } from './engine/candles';
import { BACKOFF_MS, fillDeltas, MAX_ATTEMPTS, modeFor } from './engine/exchange';
import { defaultRules, describeRule, evaluateRule, normalizeRule, validateRule } from './engine/rules';
import { ASSET_IDS, QUOTE, r6, type Attempt, type Mode, type Rule } from './engine/types';

export class HttpError extends Error {
  constructor(public status: number, message: string, public body?: unknown) {
    super(message);
  }
}

type C = Collection<any>;
type Fill = { fillId: string; qty: number; price: number };
type SubmitResult = { status: 'filled' | 'open' | 'rejected' | 'timeout'; fills: Fill[]; reason?: string; exchangeOrderId?: string };

const OPENING: Record<string, number> = { [QUOTE]: 10000, NMB: 50, QTZ: 20 };
const ACCOUNTS = [QUOTE, ...ASSET_IDS];
const ORDER_CAP = 300;
const RULE_CAP = 30;
export const SCALE_SIZES = [100, 500, 2000];
const strip = <T extends Record<string, unknown>>(d: T | null): Omit<T, '_id' | 'sid'> | null => {
  if (!d) return null;
  const { _id, sid, ...rest } = d as Record<string, unknown>;
  void _id;
  void sid;
  return rest as Omit<T, '_id' | 'sid'>;
};
const NO_ID = { projection: { _id: 0, sid: 0 } } as const;

const chains = new Map<string, Promise<unknown>>();
function serial<T>(sid: string, fn: () => Promise<T>): Promise<T> {
  const prev = chains.get(sid) ?? Promise.resolve();
  const run = prev.then(() => fn());
  const tail = run.catch(() => undefined);
  chains.set(sid, tail);
  void tail.then(() => {
    if (chains.get(sid) === tail) chains.delete(sid);
  });
  return run;
}

export class Service {
  readonly candles = allCandles();
  private sessions: C;
  private rules: C;
  private orders: C;
  private ledger: C;
  private xorders: C;
  private xbal: C;
  private logs: C;
  private scaleOrders: C;

  constructor(readonly db: Db) {
    this.sessions = db.collection('sessions');
    this.rules = db.collection('rules');
    this.orders = db.collection('orders');
    this.ledger = db.collection('ledger');
    this.xorders = db.collection('exchange_orders');
    this.xbal = db.collection('exchange_balances');
    this.logs = db.collection('log');
    this.scaleOrders = db.collection('scale_orders');
  }

  async init(): Promise<void> {
    await this.sessions.createIndex({ sid: 1 }, { unique: true });
    await this.sessions.createIndex({ touchedAt: 1 }, { expireAfterSeconds: 7200 });
    await this.rules.createIndex({ sid: 1, id: 1 }, { unique: true });
    await this.orders.createIndex({ sid: 1, id: 1 }, { unique: true });
    await this.orders.createIndex({ sid: 1, key: 1 }, { unique: true });
    await this.ledger.createIndex({ sid: 1, entryId: 1 }, { unique: true });
    await this.xorders.createIndex({ sid: 1, clientOrderId: 1 }, { unique: true });
    await this.xbal.createIndex({ sid: 1 }, { unique: true });
    await this.logs.createIndex({ sid: 1, seq: 1 });
    await this.scaleOrders.createIndex({ sid: 1, key: 1 }, { unique: true });
  }

  async sweep(): Promise<void> {
    const live = await this.sessions.distinct('sid');
    for (const c of [this.rules, this.orders, this.ledger, this.xorders, this.xbal, this.logs, this.scaleOrders]) {
      await c.deleteMany({ sid: { $nin: live } });
    }
  }

  private async wipe(sid: string): Promise<void> {
    for (const c of [this.sessions, this.rules, this.orders, this.ledger, this.xorders, this.xbal, this.logs, this.scaleOrders]) {
      await c.deleteMany({ sid });
    }
  }

  private async ensure(sid: string): Promise<void> {
    const now = new Date();
    const r = await this.sessions.updateOne(
      { sid },
      {
        $setOnInsert: { sid, cursor: 0, seq: 0, manual: 0, ledgerSeq: 0, logSeq: 0, lastTrigger: null, createdAt: now },
        $set: { touchedAt: now },
      },
      { upsert: true },
    );
    if (!r.upsertedCount) return;
    await this.rules.insertMany(defaultRules().map((r2) => ({ sid, ...r2, lastFiredCandle: null })));
    await this.xbal.insertOne({ sid, balances: { ...OPENING } });
    for (const account of ACCOUNTS) {
      await this.addLedger(sid, { entryId: `open:${account}`, account, delta: OPENING[account]!, kind: 'opening', note: 'opening balance (synthetic)' });
    }
    await this.logEvent(sid, 'Session started with synthetic balances: 10000 PUSD, 50 NMB, 20 QTZ on both the platform ledger and the simulated exchange.');
  }

  run<T>(sid: string, fn: () => Promise<T>): Promise<T> {
    return serial(sid, async () => {
      await this.ensure(sid);
      return fn();
    });
  }

  private async logEvent(sid: string, msg: string, level: 'info' | 'warn' | 'error' = 'info', orderId?: string): Promise<void> {
    const s = await this.sessions.findOneAndUpdate({ sid }, { $inc: { logSeq: 1 } }, { returnDocument: 'after' });
    await this.logs.insertOne({ sid, seq: s!.logSeq, ts: new Date().toISOString(), level, msg, orderId: orderId ?? null });
  }

  private async addLedger(
    sid: string,
    e: { entryId: string; account: string; delta: number; kind: 'opening' | 'fill' | 'adjustment'; orderId?: string; fillId?: string; note: string },
  ): Promise<boolean> {
    if (await this.ledger.findOne({ sid, entryId: e.entryId })) return false;
    const s = await this.sessions.findOneAndUpdate({ sid }, { $inc: { ledgerSeq: 1 } }, { returnDocument: 'after' });
    const seq = s!.ledgerSeq as number;
    const prev = await this.ledger.find({ sid }).sort({ seq: -1 }).limit(1).toArray();
    const prevHash = prev[0]?.hash ?? '';
    const hash = createHash('sha256').update(`${prevHash}|${seq}|${e.entryId}|${e.account}|${e.delta}|${e.kind}`).digest('hex').slice(0, 16);
    await this.ledger.insertOne({ sid, seq, ts: new Date().toISOString(), orderId: null, fillId: null, ...e, hash });
    return true;
  }

  private async platformBalances(sid: string): Promise<Record<string, number>> {
    const rows = await this.ledger.find({ sid }).toArray();
    const bal: Record<string, number> = {};
    for (const a of ACCOUNTS) bal[a] = 0;
    for (const r of rows) bal[r.account] = r6((bal[r.account] ?? 0) + r.delta);
    return bal;
  }

  private async exchangeBalances(sid: string): Promise<Record<string, number>> {
    const d = await this.xbal.findOne({ sid });
    return { ...(d?.balances ?? {}) };
  }

  async listRules(sid: string): Promise<unknown[]> {
    return (await this.rules.find({ sid }, NO_ID).sort({ _id: 1 }).toArray()) as unknown[];
  }

  private async getRule(sid: string, id: string): Promise<(Rule & { lastFiredCandle: number | null }) | null> {
    return (await this.rules.findOne({ sid, id }, NO_ID)) as (Rule & { lastFiredCandle: number | null }) | null;
  }

  async createRule(sid: string, body: unknown): Promise<unknown> {
    const errors = validateRule(body);
    if (errors.length) throw new HttpError(422, 'invalid rule', { errors });
    if ((await this.rules.countDocuments({ sid })) >= RULE_CAP) throw new HttpError(409, 'rule limit reached for this session');
    const rule: Rule = { id: `r-${randomUUID().slice(0, 8)}`, ...normalizeRule(body as Record<string, unknown>) };
    await this.rules.insertOne({ sid, ...rule, lastFiredCandle: null });
    await this.logEvent(sid, `Rule saved: ${rule.name} (${describeRule(rule)} then ${rule.action.side} ${rule.action.amount} ${QUOTE}).`);
    return rule;
  }

  async updateRule(sid: string, id: string, body: unknown): Promise<unknown> {
    if (!(await this.getRule(sid, id))) throw new HttpError(404, 'rule not found');
    const errors = validateRule(body);
    if (errors.length) throw new HttpError(422, 'invalid rule', { errors });
    const next = normalizeRule(body as Record<string, unknown>);
    await this.rules.updateOne({ sid, id }, { $set: { ...next } });
    await this.logEvent(sid, `Rule updated: ${next.name}.`);
    return { id, ...next };
  }

  async setEnabled(sid: string, id: string, enabled: unknown): Promise<unknown> {
    if (typeof enabled !== 'boolean') throw new HttpError(422, 'invalid rule', { errors: ['enabled must be true or false'] });
    const r = await this.rules.findOneAndUpdate({ sid, id }, { $set: { enabled } }, { returnDocument: 'after', projection: { _id: 0, sid: 0 } });
    if (!r) throw new HttpError(404, 'rule not found');
    await this.logEvent(sid, `Rule ${enabled ? 'enabled' : 'disabled'}: ${r.name}.`);
    return r;
  }

  async deleteRule(sid: string, id: string): Promise<void> {
    const r = await this.rules.deleteOne({ sid, id });
    if (!r.deletedCount) throw new HttpError(404, 'rule not found');
  }

  private async createIntent(
    sid: string,
    rule: Rule,
    candleIndex: number,
    triggerId: string | null,
    reason: string,
    explicitMode?: Mode,
  ): Promise<{ order: Record<string, unknown>; deduped: boolean }> {
    const key = `${rule.id}:${candleIndex}${triggerId ? `:${triggerId}` : ''}`;
    const existing = await this.orders.findOne({ sid, key }, NO_ID);
    if (existing) {
      await this.logEvent(sid, `Trigger replayed (${key}). Same idempotency key, so the platform returned ${existing.id} and placed no new order.`, 'warn', existing.id);
      return { order: existing, deduped: true };
    }
    if ((await this.orders.countDocuments({ sid })) >= ORDER_CAP) throw new HttpError(409, 'order limit reached for this session; press Reset');
    const s = await this.sessions.findOneAndUpdate({ sid }, { $inc: { seq: 1 }, $set: { lastTrigger: { ruleId: rule.id, candleIndex, triggerId } } }, { returnDocument: 'after' });
    const seq = s!.seq as number;
    const price = this.candles[rule.asset][candleIndex]!.c;
    const mode = modeFor(seq, explicitMode);
    const order = {
      sid,
      id: `ord-${String(seq).padStart(4, '0')}`,
      seq,
      key,
      ruleId: rule.id,
      ruleName: rule.name,
      reason,
      candleIndex,
      side: rule.action.side,
      asset: rule.asset,
      amount: rule.action.amount,
      price,
      qty: r6(rule.action.amount / price),
      mode,
      scheduled: explicitMode === undefined && mode !== 'ok',
      status: 'pending',
      attempts: [] as Attempt[],
      exchangeOrderId: null,
      filledQty: null,
      deadLetterReason: null,
      repairs: 0,
      reconciled: false,
      virtualMs: 0,
      createdAt: new Date().toISOString(),
    };
    await this.orders.insertOne(order);
    await this.logEvent(sid, `${rule.name} fired at candle ${candleIndex}: ${reason}. Order ${order.id} created with idempotency key ${key}${mode !== 'ok' ? ` (exchange will: ${mode})` : ''}.`, 'info', order.id);
    return { order: strip(order as Record<string, unknown>)!, deduped: false };
  }

  private async exchangeSubmit(sid: string, o: any, mode: Mode): Promise<SubmitResult> {
    const x = await this.xorders.findOne({ sid, clientOrderId: o.key });
    if (x) {
      if (!x.reportDelivered) return { status: 'open', fills: [], exchangeOrderId: x.id };
      return { status: 'filled', fills: x.fills, exchangeOrderId: x.id };
    }
    const bal = await this.exchangeBalances(sid);
    const deltas = fillDeltas(o.side, o.asset, o.qty, o.price);
    const short = Object.entries(deltas).find(([acct, d]) => d < 0 && (bal[acct] ?? 0) + d < -1e-9);
    if (short) return { status: 'rejected', fills: [], reason: `insufficient ${short[0]} balance on the exchange` };
    if (mode === 'reject') return { status: 'rejected', fills: [], reason: 'risk check: pair temporarily halted by the exchange (synthetic)' };
    const xid = `X-${String(o.seq).padStart(4, '0')}`;
    const fill: Fill = { fillId: `${xid}-f1`, qty: o.qty, price: o.price };
    await this.xorders.insertOne({
      sid,
      id: xid,
      clientOrderId: o.key,
      side: o.side,
      asset: o.asset,
      qty: o.qty,
      price: o.price,
      status: 'filled',
      fills: [fill],
      reportDelivered: mode !== 'late',
    });
    const inc: Record<string, number> = {};
    for (const [acct, d] of Object.entries(deltas)) inc[`balances.${acct}`] = d;
    await this.xbal.updateOne({ sid }, { $inc: inc });
    const nb = await this.exchangeBalances(sid);
    const fix: Record<string, number> = {};
    for (const a of ACCOUNTS) fix[`balances.${a}`] = r6(nb[a] ?? 0);
    await this.xbal.updateOne({ sid }, { $set: fix });
    if (mode === 'timeout') return { status: 'timeout', fills: [], exchangeOrderId: xid };
    if (mode === 'late') return { status: 'open', fills: [], exchangeOrderId: xid };
    if (mode === 'double') return { status: 'filled', fills: [fill, fill], exchangeOrderId: xid };
    return { status: 'filled', fills: [fill], exchangeOrderId: xid };
  }

  private async applyFill(sid: string, o: any, fill: Fill): Promise<boolean> {
    const deltas = fillDeltas(o.side, o.asset, fill.qty, fill.price);
    let applied = false;
    for (const [account, delta] of Object.entries(deltas)) {
      const ok = await this.addLedger(sid, { entryId: `${fill.fillId}:${account}`, account, delta, kind: 'fill', orderId: o.id, fillId: fill.fillId, note: `fill ${fill.fillId} for ${o.id}` });
      applied = applied || ok;
    }
    return applied;
  }

  private async attemptOrder(sid: string, o: any): Promise<void> {
    const attempts: Attempt[] = [...o.attempts];
    let virtualMs: number = o.virtualMs ?? 0;
    let status: string = 'pending';
    let exchangeOrderId: string | null = o.exchangeOrderId;
    let filledQty: number | null = o.filledQty;
    let deadLetterReason: string | null = null;
    for (;;) {
      const n = attempts.length + 1;
      const mode: Mode = n === 1 ? o.mode : 'ok';
      const res = await this.exchangeSubmit(sid, o, mode);
      if (res.exchangeOrderId) exchangeOrderId = res.exchangeOrderId;
      const base = { n, mode, atMs: virtualMs };
      if (res.status === 'timeout') {
        if (n >= MAX_ATTEMPTS) {
          attempts.push({ ...base, outcome: 'timeout', note: 'no reply from the exchange' });
          status = 'dead_letter';
          deadLetterReason = `no reply after ${MAX_ATTEMPTS} attempts`;
          await this.logEvent(sid, `${o.id} attempt ${n}: timeout. Out of retries, moved to dead-letter.`, 'error', o.id);
          break;
        }
        const backoffMs = BACKOFF_MS[Math.min(n - 1, BACKOFF_MS.length - 1)]!;
        attempts.push({ ...base, outcome: 'timeout', backoffMs, note: `no reply; retrying with the same key after ${backoffMs} ms` });
        virtualMs += backoffMs;
        await this.logEvent(sid, `${o.id} attempt ${n}: exchange timed out. Retry in ${backoffMs} ms with the same idempotency key (backoff is simulated, not slept).`, 'warn', o.id);
        continue;
      }
      if (res.status === 'rejected') {
        attempts.push({ ...base, outcome: 'rejected', note: res.reason ?? 'rejected' });
        status = 'dead_letter';
        deadLetterReason = res.reason ?? 'rejected';
        await this.logEvent(sid, `${o.id} attempt ${n}: rejected (${deadLetterReason}). Not retryable, moved to dead-letter.`, 'error', o.id);
        break;
      }
      if (res.status === 'open') {
        attempts.push({ ...base, outcome: 'open', note: 'exchange acknowledged; fill report not received yet' });
        status = 'submitted';
        await this.logEvent(sid, `${o.id} attempt ${n}: exchange acknowledged the order but has sent no fill yet. Waiting.`, 'warn', o.id);
        break;
      }
      let applied = 0;
      for (const f of res.fills) {
        if (await this.applyFill(sid, o, f)) applied += 1;
        else await this.logEvent(sid, `${o.id}: duplicate fill report ${f.fillId} ignored. The ledger already has it.`, 'warn', o.id);
      }
      attempts.push({ ...base, outcome: 'filled', note: n > 1 ? `same key returned the existing exchange order ${res.exchangeOrderId}` : `filled${res.fills.length > 1 ? ' (exchange answered twice)' : ''}` });
      status = 'filled';
      filledQty = o.qty;
      await this.logEvent(sid, `${o.id} filled: ${o.side} ${o.qty} ${o.asset} at ${o.price}. ${applied} new ledger fill${applied === 1 ? '' : 's'} recorded.`, 'info', o.id);
      break;
    }
    await this.orders.updateOne({ sid, id: o.id }, { $set: { attempts, virtualMs, status, exchangeOrderId, filledQty, deadLetterReason } });
  }

  private async drain(sid: string): Promise<void> {
    const pending = await this.orders.find({ sid, status: 'pending' }).sort({ seq: 1 }).toArray();
    for (const o of pending) await this.attemptOrder(sid, o);
  }

  async fireRule(sid: string, id: string, body: { candleIndex?: unknown; mode?: unknown; triggerId?: unknown }): Promise<unknown> {
    const rule = await this.getRule(sid, id);
    if (!rule) throw new HttpError(404, 'rule not found');
    const s = await this.sessions.findOne({ sid });
    let candleIndex = s!.cursor as number;
    if (body.candleIndex !== undefined) {
      if (!Number.isInteger(body.candleIndex) || (body.candleIndex as number) < 0 || (body.candleIndex as number) >= CANDLE_COUNT) throw new HttpError(422, 'candleIndex out of range');
      candleIndex = body.candleIndex as number;
    }
    let mode: Mode | undefined;
    if (body.mode !== undefined) {
      if (!['ok', 'timeout', 'late', 'reject', 'double'].includes(body.mode as string)) throw new HttpError(422, 'unknown mode');
      mode = body.mode as Mode;
    }
    let triggerId: string;
    if (typeof body.triggerId === 'string' && /^[a-z0-9-]{1,24}$/.test(body.triggerId)) triggerId = body.triggerId;
    else {
      const m = await this.sessions.findOneAndUpdate({ sid }, { $inc: { manual: 1 } }, { returnDocument: 'after' });
      triggerId = `manual-${m!.manual}`;
    }
    const made = await this.createIntent(sid, rule, candleIndex, triggerId, `manual trigger at candle ${candleIndex}`, mode);
    await this.drain(sid);
    const order = await this.orders.findOne({ sid, id: made.order.id as string }, NO_ID);
    return { deduped: made.deduped, order };
  }

  async replayTrigger(sid: string): Promise<unknown> {
    const s = await this.sessions.findOne({ sid });
    const t = s!.lastTrigger as { ruleId: string; candleIndex: number; triggerId: string | null } | null;
    if (!t) throw new HttpError(409, 'nothing has fired yet; fire a rule first');
    const rule = await this.getRule(sid, t.ruleId);
    if (!rule) throw new HttpError(409, 'the rule behind the last trigger was deleted');
    const made = await this.createIntent(sid, rule, t.candleIndex, t.triggerId, 'replayed trigger');
    const order = await this.orders.findOne({ sid, id: made.order.id as string }, NO_ID);
    return { deduped: made.deduped, order };
  }

  async stepFeed(sid: string, nRaw: unknown): Promise<unknown> {
    const n = Math.max(1, Math.min(48, Number.isInteger(nRaw) ? (nRaw as number) : 1));
    const fired: unknown[] = [];
    let cursor = (await this.sessions.findOne({ sid }))!.cursor as number;
    for (let k = 0; k < n && cursor < CANDLE_COUNT - 1; k++) {
      cursor += 1;
      await this.sessions.updateOne({ sid }, { $set: { cursor } });
      const balances = await this.platformBalances(sid);
      const rules = (await this.rules.find({ sid, enabled: true }).sort({ _id: 1 }).toArray()) as unknown as (Rule & { lastFiredCandle: number | null })[];
      for (const rule of rules) {
        const ev = evaluateRule(rule, { candles: this.candles, i: cursor, balances }, rule.lastFiredCandle);
        if (!ev.fire) continue;
        const made = await this.createIntent(sid, rule, cursor, null, ev.detail);
        await this.rules.updateOne({ sid, id: rule.id }, { $set: { lastFiredCandle: cursor } });
        rule.lastFiredCandle = cursor;
        fired.push(made.order);
      }
      await this.drain(sid);
    }
    return { cursor, total: CANDLE_COUNT, done: cursor >= CANDLE_COUNT - 1, fired: fired.length };
  }

  async repairOrder(sid: string, id: string): Promise<unknown> {
    const o = await this.orders.findOne({ sid, id });
    if (!o) throw new HttpError(404, 'order not found');
    if (o.status !== 'dead_letter') throw new HttpError(409, `order is ${o.status}; only a dead-lettered order can be repaired`);
    await this.orders.updateOne({ sid, id }, { $set: { status: 'pending' }, $inc: { repairs: 1 } });
    await this.logEvent(sid, `Repair: re-sending ${id} once with the same idempotency key ${o.key}.`, 'info', id);
    await this.attemptOrder(sid, { ...o, status: 'pending' });
    return this.orders.findOne({ sid, id }, NO_ID);
  }

  async deliverFill(sid: string, id: string): Promise<unknown> {
    const o = await this.orders.findOne({ sid, id });
    if (!o) throw new HttpError(404, 'order not found');
    const x = o.status === 'submitted' ? await this.xorders.findOne({ sid, clientOrderId: o.key }) : null;
    if (!x || x.reportDelivered) throw new HttpError(409, 'no undelivered fill report for this order');
    await this.logEvent(sid, `Late fill report for ${id} delivered by the exchange.`, 'info', id);
    for (const f of x.fills as Fill[]) await this.applyFill(sid, o, f);
    await this.xorders.updateOne({ sid, id: x.id }, { $set: { reportDelivered: true } });
    await this.orders.updateOne({ sid, id }, { $set: { status: 'filled', filledQty: o.qty } });
    await this.logEvent(sid, `${id} filled through the normal path; the ledger now matches the exchange.`, 'info', id);
    return this.orders.findOne({ sid, id }, NO_ID);
  }

  private async unmatched(sid: string): Promise<Record<string, unknown>[]> {
    const covered = new Set((await this.ledger.find({ sid, kind: { $in: ['fill', 'adjustment'] } }).toArray()).map((e) => e.fillId as string));
    const xs = await this.xorders.find({ sid }).sort({ id: 1 }).toArray();
    const out: Record<string, unknown>[] = [];
    for (const x of xs) {
      const missing = (x.fills as Fill[]).filter((f) => !covered.has(f.fillId));
      if (!missing.length) continue;
      const o = await this.orders.findOne({ sid, key: x.clientOrderId });
      out.push({
        orderId: o?.id ?? null,
        exchangeOrderId: x.id,
        side: x.side,
        asset: x.asset,
        qty: x.qty,
        price: x.price,
        reason: 'The exchange filled this order, but its fill report never reached the platform ledger.',
      });
    }
    return out;
  }

  async reconcile(sid: string): Promise<unknown> {
    const ledger = await this.platformBalances(sid);
    const exchange = await this.exchangeBalances(sid);
    const accounts = ACCOUNTS.map((a) => {
      const diff = r6((exchange[a] ?? 0) - (ledger[a] ?? 0));
      return { account: a, ledger: ledger[a] ?? 0, exchange: exchange[a] ?? 0, diff, status: Math.abs(diff) < 1e-6 ? 'match' : 'mismatch' };
    });
    return { accounts, unmatched: await this.unmatched(sid) };
  }

  async repairMismatch(sid: string, body: { orderId?: unknown; all?: unknown }): Promise<unknown> {
    const list = await this.unmatched(sid);
    const targets = body.all === true ? list : list.filter((u) => u.orderId === body.orderId);
    if (!targets.length) throw new HttpError(409, 'nothing to repair for that order');
    for (const u of targets) {
      const o = await this.orders.findOne({ sid, id: u.orderId as string });
      const x = await this.xorders.findOne({ sid, id: u.exchangeOrderId as string });
      if (!o || !x) continue;
      const f = (x.fills as Fill[])[0]!;
      const deltas = fillDeltas(x.side, x.asset, f.qty, f.price);
      for (const [account, delta] of Object.entries(deltas)) {
        await this.addLedger(sid, { entryId: `adj:${f.fillId}:${account}`, account, delta, kind: 'adjustment', orderId: o.id, fillId: f.fillId, note: `adjusting entry: exchange filled ${x.id}, fill report never reached the ledger` });
      }
      await this.xorders.updateOne({ sid, id: x.id }, { $set: { reportDelivered: true } });
      await this.orders.updateOne({ sid, id: o.id }, { $set: { status: 'filled', filledQty: o.qty, reconciled: true } });
      await this.logEvent(sid, `Reconcile repair for ${o.id}: appended adjusting entries. No existing ledger row was edited.`, 'info', o.id);
    }
    return this.reconcile(sid);
  }

  async scale(sid: string, body: { ruleId?: unknown; customers?: unknown }): Promise<unknown> {
    const customers = body.customers as number;
    if (!SCALE_SIZES.includes(customers)) throw new HttpError(422, `customers must be one of ${SCALE_SIZES.join(', ')}`);
    const rule = typeof body.ruleId === 'string' ? await this.getRule(sid, body.ruleId) : null;
    if (!rule) throw new HttpError(404, 'rule not found');
    const candle = (await this.sessions.findOne({ sid }))!.cursor as number;
    await this.scaleOrders.deleteMany({ sid });

    const deliver = async (worker: 'A' | 'B'): Promise<number> => {
      const docs = Array.from({ length: customers }, (_, n) => ({
        sid,
        key: `cust-${n + 1}:${rule.id}:${candle}`,
        side: rule.action.side,
        amount: rule.action.amount,
        asset: rule.asset,
        worker,
      }));
      if (worker === 'B') docs.reverse();
      try {
        return (await this.scaleOrders.insertMany(docs, { ordered: false })).insertedCount;
      } catch (e) {
        const err = e as { insertedCount?: number; writeErrors?: { code: number }[] };
        const errors = [err.writeErrors ?? []].flat();
        if (!errors.length || errors.some((w) => w.code !== 11000)) throw e;
        return err.insertedCount ?? 0;
      }
    };
    const started = performance.now();
    const [a, b] = await Promise.all([deliver('A'), deliver('B')]);
    const ms = Math.round(performance.now() - started);
    const stored = await this.scaleOrders.countDocuments({ sid });
    return { ruleName: rule.name, candle, customers, deliveries: customers * 2, stored, refused: customers * 2 - a - b, workers: { A: a, B: b }, ms };
  }

  async backtest(sid: string, body: { ruleId?: unknown; rule?: unknown }): Promise<unknown> {
    let rule: Rule;
    if (typeof body.ruleId === 'string') {
      const r = await this.getRule(sid, body.ruleId);
      if (!r) throw new HttpError(404, 'rule not found');
      rule = r;
    } else {
      const errors = validateRule(body.rule);
      if (errors.length) throw new HttpError(422, 'invalid rule', { errors });
      rule = { id: 'draft', ...normalizeRule(body.rule as Record<string, unknown>) };
    }
    return { ruleName: rule.name, ...backtest(rule, this.candles) };
  }

  async state(sid: string): Promise<unknown> {
    const s = (await this.sessions.findOne({ sid }, NO_ID))!;
    const ledgerRows = await this.ledger.find({ sid }, NO_ID).sort({ seq: -1 }).limit(80).toArray();
    return {
      session: { cursor: s.cursor, total: CANDLE_COUNT, lastTrigger: s.lastTrigger, quote: QUOTE },
      rules: await this.listRules(sid),
      orders: await this.orders.find({ sid }, NO_ID).sort({ seq: -1 }).limit(60).toArray(),
      log: await this.logs.find({ sid }, NO_ID).sort({ seq: -1 }).limit(120).toArray(),
      ledger: ledgerRows,
      reconcile: await this.reconcile(sid),
    };
  }

  async runlog(sid: string, status?: string): Promise<unknown[]> {
    const filter: Record<string, unknown> = { sid };
    if (status && ['pending', 'submitted', 'filled', 'dead_letter'].includes(status)) filter.status = status;
    return this.orders.find(filter, NO_ID).sort({ seq: 1 }).limit(100).toArray();
  }

  async getOrder(sid: string, id: string): Promise<unknown> {
    const o = await this.orders.findOne({ sid, id }, NO_ID);
    if (!o) throw new HttpError(404, 'order not found');
    return o;
  }

  async reset(sid: string): Promise<void> {
    await this.wipe(sid);
  }
}
