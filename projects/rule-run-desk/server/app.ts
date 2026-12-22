import express, { type NextFunction, type Request, type RequestHandler, type Response } from 'express';
import fs from 'node:fs';
import path from 'node:path';
import { handleMcp } from './mcp';
import { HttpError, type Service } from './service';
import { ASSET_IDS, ASSET_NAMES, type AssetId } from './engine/types';
import { TEMPLATES } from './engine/rules';

const SID = /^[A-Za-z0-9-]{8,64}$/;
const wrap = (fn: (req: Request, res: Response) => Promise<unknown>): RequestHandler => (req, res, next) => {
  fn(req, res).catch(next);
};
const sidOf = (req: Request): string => {
  const sid = req.header('x-session') ?? (typeof req.query.session === 'string' ? req.query.session : '');
  if (!SID.test(sid)) throw new HttpError(400, 'missing or invalid X-Session header (8 to 64 letters, digits or dashes)');
  return sid;
};
const ID = /^[A-Za-z0-9-]{1,40}$/;
const idParam = (req: Request): string => {
  const id = req.params.id ?? '';
  if (!ID.test(id)) throw new HttpError(400, 'invalid id');
  return id;
};

export function createApp(svc: Service, opts: { webDir?: string } = {}): express.Express {
  const app = express();
  app.disable('x-powered-by');
  app.use(express.json({ limit: '20kb' }));

  app.get('/health', wrap(async (_req, res) => {
    await svc.db.command({ ping: 1 });
    res.json({ ok: true });
  }));

  const api = express.Router();
  api.use((_req, res, next) => {
    res.set('Cache-Control', 'no-store');
    next();
  });
  api.get('/templates', (_req, res) => {
    res.json({ templates: TEMPLATES, assets: ASSET_IDS.map((id) => ({ id, name: ASSET_NAMES[id] })) });
  });
  api.get('/candles/:asset', (req, res) => {
    const asset = req.params.asset as AssetId;
    if (!ASSET_IDS.includes(asset)) throw new HttpError(404, 'unknown asset');
    res.json({ asset, candles: svc.candles[asset] });
  });
  api.get('/state', wrap(async (req, res) => {
    const sid = sidOf(req);
    res.json(await svc.run(sid, () => svc.state(sid)));
  }));
  api.post('/reset', wrap(async (req, res) => {
    const sid = sidOf(req);
    await svc.run(sid, () => svc.reset(sid));
    res.json(await svc.run(sid, () => svc.state(sid)));
  }));
  api.get('/rules', wrap(async (req, res) => {
    const sid = sidOf(req);
    res.json({ rules: await svc.run(sid, () => svc.listRules(sid)) });
  }));
  api.post('/rules', wrap(async (req, res) => {
    const sid = sidOf(req);
    res.status(201).json(await svc.run(sid, () => svc.createRule(sid, req.body)));
  }));
  api.put('/rules/:id', wrap(async (req, res) => {
    const sid = sidOf(req);
    const id = idParam(req);
    res.json(await svc.run(sid, () => svc.updateRule(sid, id, req.body)));
  }));
  api.patch('/rules/:id', wrap(async (req, res) => {
    const sid = sidOf(req);
    const id = idParam(req);
    res.json(await svc.run(sid, () => svc.setEnabled(sid, id, (req.body as { enabled?: unknown })?.enabled)));
  }));
  api.delete('/rules/:id', wrap(async (req, res) => {
    const sid = sidOf(req);
    const id = idParam(req);
    await svc.run(sid, () => svc.deleteRule(sid, id));
    res.status(204).end();
  }));
  api.post('/rules/:id/fire', wrap(async (req, res) => {
    const sid = sidOf(req);
    const id = idParam(req);
    res.json(await svc.run(sid, () => svc.fireRule(sid, id, req.body ?? {})));
  }));
  api.post('/triggers/replay', wrap(async (req, res) => {
    const sid = sidOf(req);
    res.json(await svc.run(sid, () => svc.replayTrigger(sid)));
  }));
  api.post('/feed/step', wrap(async (req, res) => {
    const sid = sidOf(req);
    res.json(await svc.run(sid, () => svc.stepFeed(sid, (req.body as { n?: unknown })?.n)));
  }));
  api.get('/orders', wrap(async (req, res) => {
    const sid = sidOf(req);
    const status = typeof req.query.status === 'string' ? req.query.status : undefined;
    res.json({ orders: await svc.run(sid, () => svc.runlog(sid, status)) });
  }));
  api.get('/orders/:id', wrap(async (req, res) => {
    const sid = sidOf(req);
    const id = idParam(req);
    res.json(await svc.run(sid, () => svc.getOrder(sid, id)));
  }));
  api.post('/orders/:id/repair', wrap(async (req, res) => {
    const sid = sidOf(req);
    const id = idParam(req);
    res.json(await svc.run(sid, () => svc.repairOrder(sid, id)));
  }));
  api.post('/orders/:id/deliver-fill', wrap(async (req, res) => {
    const sid = sidOf(req);
    const id = idParam(req);
    res.json(await svc.run(sid, () => svc.deliverFill(sid, id)));
  }));
  api.get('/reconcile', wrap(async (req, res) => {
    const sid = sidOf(req);
    res.json(await svc.run(sid, () => svc.reconcile(sid)));
  }));
  api.post('/reconcile/repair', wrap(async (req, res) => {
    const sid = sidOf(req);
    res.json(await svc.run(sid, () => svc.repairMismatch(sid, req.body ?? {})));
  }));
  api.post('/scale', wrap(async (req, res) => {
    const sid = sidOf(req);
    res.json(await svc.run(sid, () => svc.scale(sid, req.body ?? {})));
  }));
  api.post('/backtest', wrap(async (req, res) => {
    const sid = sidOf(req);
    res.json(await svc.run(sid, () => svc.backtest(sid, req.body ?? {})));
  }));
  api.use((_req, _res, next) => next(new HttpError(404, 'not found')));
  app.use('/api', api);

  app.post('/mcp', wrap(async (req, res) => {
    const sid = sidOf(req);
    const reply = await handleMcp(svc, sid, req.body ?? {});
    if (reply === null) res.status(202).end();
    else res.json(reply);
  }));

  const webDir = opts.webDir ?? process.env.WEB_DIR ?? path.resolve(process.cwd(), 'dist/web');
  if (fs.existsSync(path.join(webDir, 'index.html'))) {
    app.use(express.static(webDir, { index: 'index.html', maxAge: '1h' }));
    app.get('/', (_req, res) => res.sendFile(path.join(webDir, 'index.html')));
  }

  app.use((err: unknown, _req: Request, res: Response, _next: NextFunction) => {
    void _next;
    if (err instanceof HttpError) {
      res.status(err.status).json({ error: err.message, ...(err.body as object | undefined) });
      return;
    }
    if ((err as { type?: string })?.type === 'entity.parse.failed') {
      res.status(400).json({ error: 'invalid JSON body' });
      return;
    }
    console.error(err);
    res.status(500).json({ error: 'internal error' });
  });
  return app;
}
