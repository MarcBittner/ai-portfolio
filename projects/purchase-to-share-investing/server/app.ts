import { createHmac, randomBytes, randomUUID, timingSafeEqual } from 'node:crypto';
import express, { type NextFunction, type Request, type Response } from 'express';
import { ObjectId } from 'mongodb';
import { BRANDS, brandById, MICRO, SHOPS } from './catalog';
import type { Account, BrokerMode, Store } from './db';
import { ingest, investedThisMonth, reconcile, replay, workOne, type CardEvent, type Options } from './pipeline';

export interface Secrets {
  session: string;
  webhook: string;
}

export const randomSecrets = (): Secrets => ({ session: randomBytes(32).toString('hex'), webhook: randomBytes(32).toString('hex') });

export const sign = (body: string, secret: string) => createHmac('sha256', secret).update(body).digest('hex');

function verified(body: string, signature: string, secret: string) {
  const want = Buffer.from(sign(body, secret));
  const got = Buffer.from(signature);
  return want.length === got.length && timingSafeEqual(want, got);
}

const MAX_PURCHASES = 60;
const AMOUNTS = [100, 200, 500, 1000];
const CAPS = [500, 2500, 10000];

class Refused extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

function readEvent(raw: string): CardEvent {
  let e: Partial<CardEvent>;
  try {
    e = JSON.parse(raw);
  } catch {
    throw new Refused(400, 'Body is not JSON');
  }
  const text = (v: unknown, max: number): v is string => typeof v === 'string' && v.length > 0 && v.length <= max;
  if (!text(e.accountId, 64) || !text(e.bankTxnId, 64) || !text(e.descriptor, 80)) throw new Refused(422, 'Missing or oversized field');
  if (!Number.isInteger(e.amountCents) || e.amountCents! <= 0 || e.amountCents! > 10_000_000) throw new Refused(422, 'Bad amount');
  return { accountId: e.accountId, bankTxnId: e.bankTxnId, descriptor: e.descriptor, amountCents: e.amountCents! };
}

export function createApp(store: Store, opt: Options, secrets: Secrets, staticDir?: string) {
  const app = express();
  app.disable('x-powered-by');

  async function receive(raw: string, signature: string) {
    if (!verified(raw, signature, secrets.webhook)) throw new Refused(401, 'Bad signature. Nothing was saved');
    const event = readEvent(raw);
    if (!(await store.accounts.findOne({ _id: event.accountId }))) throw new Refused(404, 'No such account');
    return ingest(store, event, opt);
  }

  app.get('/health', async (_req, res) => {
    await store.db.command({ ping: 1 });
    res.json({ ok: true });
  });

  app.post('/api/webhooks/card', express.text({ type: '*/*', limit: '4kb' }), async (req, res) => {
    res.status(202).json(await receive(String(req.body), String(req.get('x-signature') ?? '')));
  });

  app.use(express.json({ limit: '4kb' }));

  async function newAccount(): Promise<string> {
    const id = randomUUID();
    await store.accounts.insertOne({ _id: id, broker: 'up', monthlyCapCents: 2500, rules: {}, learned: {}, createdAt: opt.now() });
    for (const key of ['coffee', 'stream', 'grocer', 'coffee'] as const) {
      const shop = SHOPS.find((s) => s.key === key)!;
      await ingest(store, { accountId: id, bankTxnId: randomUUID(), descriptor: shop.descriptor, amountCents: shop.amountCents }, opt);
      await workOne(store, opt, id);
    }
    return id;
  }

  app.post('/api/session', async (_req, res) => {
    if ((await store.accounts.estimatedDocumentCount()) >= 2000) throw new Refused(429, 'The demo is full. Try again later');
    const id = await newAccount();
    res.status(201).json({ token: `${id}.${sign(id, secrets.session)}` });
  });

  const me = express.Router();
  me.use(async (req: Request, res: Response, next: NextFunction) => {
    const [id = '', mac = ''] = String(req.get('authorization') ?? '').replace(/^Bearer /, '').split('.');
    const account = verified(id, mac, secrets.session) ? await store.accounts.findOne({ _id: id }) : null;
    if (!account) return next(new Refused(401, 'Sign in again'));
    res.locals.account = account;
    next();
  });
  const account = (res: Response) => res.locals.account as Account;

  me.get('/state', async (_req, res) => {
    const a = account(res);
    const [purchases, ledger, check, month] = await Promise.all([
      store.purchases.find({ accountId: a._id }).sort({ createdAt: -1, _id: -1 }).limit(20).toArray(),
      store.ledger.find({ accountId: a._id }).toArray(),
      reconcile(store, a._id),
      investedThisMonth(store, a._id, opt.now()),
    ]);
    const holdings = BRANDS.filter((b) => b.ticker)
      .map((b) => {
        const mine = ledger.filter((l) => l.brandId === b.id);
        const micro = mine.reduce((n, l) => n + l.micro, 0);
        return {
          brandId: b.id,
          name: b.name,
          ticker: b.ticker!,
          shares: micro / MICRO,
          investedCents: mine.reduce((n, l) => n + l.cents, 0),
          valueCents: Math.round((micro * b.priceCents) / MICRO),
        };
      });
    res.json({
      broker: a.broker,
      monthlyCapCents: a.monthlyCapCents,
      monthCents: month,
      holdings,
      rules: holdings.map((h) => ({ brandId: h.brandId, name: h.name, ...(a.rules[h.brandId] ?? { amountCents: 100, paused: false }) })),
      purchases: purchases.map((p) => ({
        id: p._id.toHexString(),
        descriptor: p.descriptor,
        shop: p.brandId ? brandById(p.brandId)?.name : undefined,
        amountCents: p.amountCents,
        status: p.status,
        note: p.note,
        trail: p.trail.map((t) => ({ step: t.step, ok: t.ok, detail: t.detail })),
      })),
      reconciliation: check,
      shops: SHOPS.map((s) => ({ key: s.key, label: s.label, amountCents: s.amountCents })),
    });
  });

  /** Plays the bank: builds a card event, signs it and sends it through the webhook checks. */
  me.post('/sandbox/purchase', async (req, res) => {
    const a = account(res);
    const kind = req.body?.kind;
    if ((await store.purchases.countDocuments({ accountId: a._id })) >= MAX_PURCHASES) {
      throw new Refused(429, 'Purchase limit for this demo account. Press Start over');
    }
    let event: CardEvent;
    if (kind === 'resend') {
      const last = await store.purchases.findOne({ accountId: a._id }, { sort: { createdAt: -1, _id: -1 } });
      if (!last) throw new Refused(409, 'Nothing to send again');
      event = { accountId: a._id, bankTxnId: last.bankTxnId, descriptor: last.descriptor, amountCents: last.amountCents };
    } else {
      const shop = SHOPS.find((s) => s.key === (kind === 'forged' ? 'coffee' : kind));
      if (!shop) throw new Refused(422, 'Unknown shop');
      event = { accountId: a._id, bankTxnId: randomUUID(), descriptor: shop.descriptor, amountCents: shop.amountCents };
    }
    const raw = JSON.stringify(event);
    res.status(202).json(await receive(raw, sign(raw, kind === 'forged' ? 'not-the-bank' : secrets.webhook)));
  });

  me.post('/broker', async (req, res) => {
    const mode = req.body?.mode as BrokerMode;
    if (!['up', 'down', 'lost-reply'].includes(mode)) throw new Refused(422, 'Unknown broker mode');
    await store.accounts.updateOne({ _id: account(res)._id }, { $set: { broker: mode } });
    res.json({ broker: mode });
  });

  me.put('/rules/:brandId', async (req, res) => {
    const brand = BRANDS.find((b) => b.id === req.params.brandId && b.ticker);
    const { amountCents, paused } = req.body ?? {};
    if (!brand || !AMOUNTS.includes(amountCents) || typeof paused !== 'boolean') throw new Refused(422, 'Bad rule');
    await store.accounts.updateOne({ _id: account(res)._id }, { $set: { [`rules.${brand.id}`]: { amountCents, paused } } });
    res.json({ brandId: brand.id, amountCents, paused });
  });

  me.put('/cap', async (req, res) => {
    const cents = req.body?.monthlyCapCents;
    if (!CAPS.includes(cents)) throw new Refused(422, 'Bad limit');
    await store.accounts.updateOne({ _id: account(res)._id }, { $set: { monthlyCapCents: cents } });
    res.json({ monthlyCapCents: cents });
  });

  me.post('/purchases/:id/replay', async (req, res) => {
    if (!ObjectId.isValid(req.params.id)) throw new Refused(404, 'No such purchase');
    const ok = await replay(store, account(res)._id, new ObjectId(req.params.id), req.body?.brandId, opt);
    if (!ok) throw new Refused(409, 'That purchase cannot be replayed');
    res.status(202).json({ queued: true });
  });

  app.use('/api/me', me);
  app.use('/api', (_req, _res, next) => next(new Refused(404, 'Not found')));
  if (staticDir) app.use(express.static(staticDir));

  app.use((err: Error & { status?: number }, _req: Request, res: Response, _next: NextFunction) => {
    const status = err.status ?? 500;
    if (status === 500) console.error(err);
    res.status(status).json({ error: status === 500 ? 'Something went wrong' : err.message });
  });
  return app;
}
