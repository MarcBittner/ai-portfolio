import { fileURLToPath } from 'node:url';
import express, { type Request, type Response } from 'express';
import { Refused } from './desk.js';
import type { System } from './system.js';

export function buildApp(system: System) {
  const { desk, db, connection } = system;
  const app = express();
  app.disable('x-powered-by');
  app.use(express.json({ limit: '2kb' }));

  app.get('/health', async (_req, res) => {
    try {
      await Promise.all([db.query('select 1'), connection.ping()]);
      res.json({ ok: true });
    } catch {
      res.status(503).json({ ok: false });
    }
  });

  const visit = (req: Request) => {
    const id = String(req.get('x-visit') ?? '');
    if (!/^[a-f0-9]{32}$/.test(id)) throw new Refused('This visit has expired. Reload the page.', 404);
    return id;
  };
  const done = (work: (req: Request) => Promise<unknown>) => async (req: Request, res: Response) => {
    res.json((await work(req)) ?? { ok: true });
  };

  app.post('/api/start', async (req, res) => {
    const given = String(req.body?.visit ?? '');
    const answer = await desk.open(/^[a-f0-9]{32}$/.test(given) ? given : undefined);
    res.status(answer.working ? 202 : 200).json(answer);
  });
  app.get('/api/state', done((req) => desk.state(visit(req), typeof req.query.loosen === 'string' && req.query.loosen ? req.query.loosen : undefined)));
  app.get('/api/trace/:source/:id', done(async (req) => ({ lines: await desk.trace(visit(req), String(req.params.source), String(req.params.id)) })));
  app.post('/api/answer', done((req) => desk.answer(visit(req), String(req.body?.ref), String(req.body?.answer))));
  app.post('/api/undo', done((req) => desk.undo(visit(req), Number(req.body?.link))));
  app.post('/api/loosened', done((req) => desk.applyLoosened(visit(req), String(req.body?.rule))));
  app.post('/api/resend', done((req) => desk.resend(visit(req))));
  app.post('/api/chart/break', done((req) => desk.breakChart(visit(req))));
  app.post('/api/chart/restore', done((req) => desk.restoreChart(visit(req))));
  app.post('/api/reset', done(async (req) => {
    await desk.reset(visit(req));
  }));

  app.use(express.static(fileURLToPath(new URL('../web', import.meta.url))));

  app.use((error: Error & { status?: number }, _req: Request, res: Response, _next: express.NextFunction) => {
    if (error instanceof Refused) return void res.status(error.status).json({ error: error.message });
    const bad = error.status && error.status < 500;
    if (!bad) console.error(error);
    res.status(bad ? error.status! : 500).json({ error: bad ? 'The request could not be read.' : 'Something went wrong. Try again.' });
  });
  return app;
}
