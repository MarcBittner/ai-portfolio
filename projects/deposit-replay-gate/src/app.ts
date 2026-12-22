import { randomBytes } from 'node:crypto';
import express from 'express';
import type { Db } from 'mongodb';
import { emptyAccount, type Account } from './handler.ts';
import { receive } from './receive.ts';
import { replay, safeguards } from './replay.ts';
import release from '../release.json' with { type: 'json' };

type Run = { at: Date; guard: ReturnType<typeof safeguards>; failed: number; ready: boolean };

const KEEP = 8;

export async function createApp(db: Db, secret = process.env.PARTNER_SECRET ?? randomBytes(24).toString('hex')) {
  const accounts = db.collection<Account>('accounts');
  const runs = db.collection<Run>('runs');
  await accounts.updateOne({ _id: 'acct_ada' }, { $setOnInsert: emptyAccount('acct_ada') }, { upsert: true });

  const app = express();
  app.disable('x-powered-by');

  app.get('/health', async (_req, res) => {
    await db.command({ ping: 1 });
    res.json({ ok: true });
  });

  app.post('/v1/partner/events', express.text({ type: '*/*', limit: '8kb' }), async (req, res, next) => {
    try {
      const raw = typeof req.body === 'string' ? req.body : '';
      const done = await receive(accounts, raw, req.get('x-partner-signature') ?? '', secret, release);
      res.status(done.status).json(done);
    } catch (e) {
      next(e);
    }
  });

  app.post('/api/replays', express.json({ limit: '2kb' }), async (req, res, next) => {
    try {
      const guard = safeguards(req.body);
      const out = await replay(accounts, guard);
      await runs.insertOne({ at: new Date(), guard, failed: out.failed, ready: out.ready });
      const old = await runs.find({}, { projection: { _id: 1 } }).sort({ at: -1 }).skip(KEEP).toArray();
      if (old.length) await runs.deleteMany({ _id: { $in: old.map((r) => r._id) } });
      res.json(out);
    } catch (e) {
      next(e);
    }
  });

  app.get('/api/replays', async (_req, res, next) => {
    try {
      res.json(await runs.find({}, { projection: { _id: 0 } }).sort({ at: -1 }).limit(KEEP).toArray());
    } catch (e) {
      next(e);
    }
  });

  app.use(express.static('dist'));
  return app;
}
