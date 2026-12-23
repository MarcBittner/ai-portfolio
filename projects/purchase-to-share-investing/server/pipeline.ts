import { ObjectId } from 'mongodb';
import { brandById, cleanDescriptor, matchBrand, microShares, MICRO } from './catalog';
import { isDuplicateKey, type Account, type BrokerOrder, type Job, type Purchase, type Status, type Store } from './db';

export const MAX_RECEIVES = 3;
const VISIBILITY_MS = 30_000;

export interface Options {
  now: () => Date;
  retryMs: number;
}

export interface CardEvent {
  accountId: string;
  bankTxnId: string;
  descriptor: string;
  amountCents: number;
}

/** Stores the purchase once per bank transaction id and queues it. */
export async function ingest(store: Store, event: CardEvent, opt: Options): Promise<{ duplicate: boolean }> {
  const at = opt.now();
  let purchaseId: ObjectId;
  try {
    const r = await store.purchases.insertOne({
      ...event,
      status: 'queued',
      note: 'Waiting in the queue',
      trail: [{ at, step: 'Received', ok: true, detail: 'Signature checked, purchase saved' }],
      createdAt: at,
    });
    purchaseId = r.insertedId;
  } catch (e) {
    if (!isDuplicateKey(e)) throw e;
    await store.purchases.updateOne(
      { accountId: event.accountId, bankTxnId: event.bankTxnId },
      { $push: { trail: { at, step: 'Duplicate', ok: true, detail: 'Bank sent it again. Ignored, nothing bought twice' } } },
    );
    return { duplicate: true };
  }
  await enqueue(store, event.accountId, purchaseId, at);
  return { duplicate: false };
}

export async function enqueue(store: Store, accountId: string, purchaseId: ObjectId, at: Date) {
  await store.jobs.insertOne({ _id: new ObjectId(), accountId, purchaseId, state: 'ready', receives: 0, availableAt: at, createdAt: at });
}

async function finish(store: Store, p: Purchase, status: Status, note: string, step: string, at: Date, extra: Partial<Purchase> = {}) {
  await store.purchases.updateOne(
    { _id: p._id },
    { $set: { status, note, ...extra }, $push: { trail: { at, step, ok: status !== 'failed', detail: note } } },
  );
}

/** Stands in for a brokerage API: it accepts each client order id once. */
async function placeOrder(store: Store, account: Account, order: BrokerOrder): Promise<BrokerOrder> {
  if (account.broker === 'down') throw new Error('Broker did not answer');
  const before = await store.brokerOrders.findOne({ clientOrderId: order.clientOrderId });
  if (before) return before;
  await store.brokerOrders.insertOne({ ...order });
  if (account.broker === 'lost-reply') throw new Error('Broker took the order but its reply was lost');
  return order;
}

export async function investedThisMonth(store: Store, accountId: string, now: Date): Promise<number> {
  const since = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), 1));
  const [sum] = await store.brokerOrders
    .aggregate<{ cents: number }>([{ $match: { accountId, createdAt: { $gte: since } } }, { $group: { _id: null, cents: { $sum: '$cents' } } }])
    .toArray();
  return sum?.cents ?? 0;
}

/** Match, decide, order, post. Every step is safe to run again after a crash or a timeout. */
async function invest(store: Store, job: Job, opt: Options) {
  const p = await store.purchases.findOne({ _id: job.purchaseId });
  const account = await store.accounts.findOne({ _id: job.accountId });
  if (!p || !account || p.status === 'invested') return;
  const at = opt.now();

  const brand = matchBrand(p.descriptor, account.learned);
  if (!brand) return finish(store, p, 'needs-match', `No shop matches "${p.descriptor}"`, 'Match', at);
  if (!brand.ticker) return finish(store, p, 'skipped', `${brand.name} has no public stock`, 'Match', at, { brandId: brand.id });
  const rule = account.rules[brand.id] ?? { amountCents: 100, paused: false };
  if (rule.paused) return finish(store, p, 'skipped', `You paused ${brand.name}`, 'Rule', at, { brandId: brand.id });

  const clientOrderId = `buy-${p._id!.toHexString()}`;
  const sent = await store.brokerOrders.findOne({ clientOrderId });
  if (!sent && (await investedThisMonth(store, account._id, at)) + rule.amountCents > account.monthlyCapCents) {
    return finish(store, p, 'skipped', 'Monthly limit reached', 'Rule', at, { brandId: brand.id });
  }
  const order = await placeOrder(store, account, {
    accountId: account._id,
    clientOrderId,
    ticker: brand.ticker,
    cents: rule.amountCents,
    micro: microShares(rule.amountCents, brand.priceCents),
    createdAt: at,
  });
  try {
    await store.ledger.insertOne({
      accountId: order.accountId,
      clientOrderId,
      ticker: order.ticker,
      cents: order.cents,
      micro: order.micro,
      brandId: brand.id,
      createdAt: at,
    });
  } catch (e) {
    if (!isDuplicateKey(e)) throw e;
  }
  const shares = (order.micro / MICRO).toFixed(4);
  await finish(store, p, 'invested', `$${(order.cents / 100).toFixed(2)} bought ${shares} shares of ${order.ticker}`, 'Buy and post', at, {
    brandId: brand.id,
    investCents: order.cents,
  });
}

/** One queue receive. A job that keeps failing moves to the dead-letter list. */
export async function workOne(store: Store, opt: Options, accountId?: string): Promise<boolean> {
  const at = opt.now();
  const job = await store.jobs.findOneAndUpdate(
    { state: 'ready', availableAt: { $lte: at }, ...(accountId ? { accountId } : {}) },
    { $inc: { receives: 1 }, $set: { availableAt: new Date(at.getTime() + VISIBILITY_MS) } },
    { sort: { availableAt: 1 }, returnDocument: 'after' },
  );
  if (!job) return false;
  try {
    await invest(store, job, opt);
    await store.jobs.updateOne({ _id: job._id }, { $set: { state: 'done' } });
  } catch (e) {
    const reason = (e as Error).message;
    const dead = job.receives >= MAX_RECEIVES;
    const note = dead ? `${reason}. Gave up after ${MAX_RECEIVES} tries` : `${reason}. Trying again`;
    await store.purchases.updateOne(
      { _id: job.purchaseId },
      { $set: { status: dead ? 'failed' : 'queued', note }, $push: { trail: { at, step: `Try ${job.receives}`, ok: false, detail: note } } },
    );
    await store.jobs.updateOne(
      { _id: job._id },
      { $set: dead ? { state: 'dead' } : { availableAt: new Date(at.getTime() + opt.retryMs * job.receives) } },
    );
  }
  return true;
}

/** Puts a failed or unmatched purchase back on the queue; optionally teaches the shop name first. */
export async function replay(store: Store, accountId: string, purchaseId: ObjectId, brandId: string | undefined, opt: Options) {
  const p = await store.purchases.findOne({ _id: purchaseId, accountId });
  if (!p || (p.status !== 'failed' && p.status !== 'needs-match')) return false;
  if (p.status === 'needs-match') {
    if (!brandId || !brandById(brandId)) return false;
    const name = cleanDescriptor(p.descriptor);
    await store.accounts.updateOne({ _id: accountId }, { $set: { [`learned.${name}`]: brandId } });
  }
  const at = opt.now();
  const claimed = await store.purchases.updateOne(
    { _id: purchaseId, status: p.status },
    { $set: { status: 'queued', note: 'Waiting in the queue' }, $push: { trail: { at, step: 'Replay', ok: true, detail: 'Put back on the queue' } } },
  );
  if (!claimed.modifiedCount) return false;
  await enqueue(store, accountId, purchaseId, at);
  return true;
}

export interface Reconciliation {
  brokerOrders: number;
  ledgerEntries: number;
  missingFromLedger: string[];
  ok: boolean;
}

export async function reconcile(store: Store, accountId: string): Promise<Reconciliation> {
  const [orders, entries] = await Promise.all([
    store.brokerOrders.find({ accountId }).toArray(),
    store.ledger.find({ accountId }).toArray(),
  ]);
  const posted = new Map(entries.map((e) => [e.clientOrderId, e]));
  const missing = orders.filter((o) => {
    const e = posted.get(o.clientOrderId);
    return !e || e.cents !== o.cents || e.micro !== o.micro;
  });
  return {
    brokerOrders: orders.length,
    ledgerEntries: entries.length,
    missingFromLedger: missing.map((o) => `$${(o.cents / 100).toFixed(2)} of ${o.ticker}`),
    ok: missing.length === 0 && orders.length === entries.length,
  };
}

