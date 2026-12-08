import * as fs from 'node:fs';
import * as http from 'node:http';
import * as path from 'node:path';
import { Deps, closeBrowser, execute, newRun } from './agent';
import { PlanCache } from './cache';
import { EvalReport, runEval } from './eval';
import { GOALS } from './goals';
import { llmAvailable } from './llm';
import { targetHtml } from './target';
import { PlannerKind, Run, VARIANTS, Variant } from './types';

const PUBLIC = path.join(__dirname, '..', '..', 'public');
const TYPES: Record<string, string> = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8' };

export function createServer(cacheFile: string | null) {
  const cache = new PlanCache(cacheFile);
  const deps: Deps = { port: 0, cache };
  const runs = new Map<string, Run>();
  const order: string[] = [];
  let chain: Promise<unknown> = Promise.resolve();
  let evalState: { running: boolean; done: number; total: number; report: EvalReport | null; error: string } = { running: false, done: 0, total: 0, report: null, error: '' };

  const enqueue = (fn: () => Promise<void>) => {
    chain = chain.then(fn, fn);
  };

  const json = (res: http.ServerResponse, code: number, body: unknown) => {
    res.writeHead(code, { 'content-type': 'application/json', 'cache-control': 'no-store' });
    res.end(JSON.stringify(body));
  };

  const view = (r: Run) => ({ id: r.id, goal: r.goal, variant: r.variant, status: r.status, steps: r.steps, repairs: r.repairs, metrics: r.metrics, cacheState: r.cacheState, planner: r.planner, plannerLabel: r.plannerLabel, note: r.note, useCache: r.useCache, heal: r.heal, shots: r.shotData.length });

  const readBody = (req: http.IncomingMessage) =>
    new Promise<any>((resolve) => {
      let b = '';
      req.on('data', (c) => {
        b += c;
        if (b.length > 20000) req.destroy();
      });
      req.on('end', () => {
        try {
          resolve(JSON.parse(b || '{}'));
        } catch {
          resolve({});
        }
      });
    });

  async function startRun(body: any, visitor: string) {
    const goal = String(body.goal ?? '').slice(0, 400).trim();
    const variant = VARIANTS.includes(body.variant) ? (body.variant as Variant) : 'original';
    if (!goal) throw new Error('goal is required');
    const planner: PlannerKind = body.planner === 'llm' ? 'llm' : 'rules';
    const mk = (g: string, v: Variant, useCache: boolean, heal: boolean, shots: boolean, delay: number) => {
      const r = newRun(Math.random().toString(36).slice(2, 10), { goal: g, variant: v, useCache, heal, planner, delayMs: delay, shots });
      runs.set(r.id, r);
      order.push(r.id);
      while (order.length > 30) runs.delete(order.shift()!);
      return r;
    };
    const useCache = body.useCache !== false;
    if (body.fresh) cache.delete(goal);
    const prime = useCache && body.ensureCache && !cache.get(goal) ? mk(goal, 'original', true, false, false, 0) : null;
    const run = mk(goal, variant, useCache, body.heal !== false, true, Math.min(Number(body.delayMs ?? 450), 2000));
    if (prime) enqueue(() => execute(prime, { ...deps, visitor }));
    enqueue(() => execute(run, { ...deps, visitor }));
    return run;
  }

  const server = http.createServer(async (req, res) => {
    const u = new URL(req.url ?? '/', 'http://x');
    const p = u.pathname;
    const visitor = String(req.headers['x-forwarded-for'] ?? req.socket.remoteAddress ?? '').split(',')[0].trim();
    try {
      if (p === '/health') return json(res, 200, { ok: true });
      if (p === '/target/' || p === '/target') {
        const v = u.searchParams.get('v') as Variant;
        res.writeHead(200, { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' });
        return res.end(targetHtml(VARIANTS.includes(v) ? v : 'original'));
      }
      if (p === '/api/config') return json(res, 200, { goals: GOALS, variants: VARIANTS, llm: llmAvailable() });
      if (p === '/api/run' && req.method === 'POST') {
        const r = await startRun(await readBody(req), visitor);
        return json(res, 200, view(r));
      }
      let m = p.match(/^\/api\/runs\/(\w+)(?:\/(pause|resume|step|stop|shot\/(\d+)))?$/);
      if (m) {
        const r = runs.get(m[1]);
        if (!r) return json(res, 404, { error: 'unknown run' });
        const act = m[2]?.split('/')[0];
        if (act === 'shot') {
          const buf = r.shotData[Number(m[3])];
          if (!buf) return json(res, 404, { error: 'no screenshot' });
          res.writeHead(200, { 'content-type': 'image/jpeg', 'cache-control': 'max-age=3600' });
          return res.end(buf);
        }
        if (act === 'pause') r.paused = true;
        if (act === 'resume') {
          r.paused = false;
          r.stepOnce = false;
        }
        if (act === 'step') {
          r.paused = true;
          r.stepOnce = true;
        }
        if (act === 'stop') r.stop = true;
        return json(res, 200, view(r));
      }
      if (p === '/api/cache') return json(res, 200, cache.list());
      if (p === '/api/cache/reset' && req.method === 'POST') {
        cache.clear();
        return json(res, 200, { ok: true });
      }
      if (p === '/api/eval') return json(res, 200, evalState);
      if (p === '/api/eval/run' && req.method === 'POST') {
        if (!evalState.running) {
          evalState = { running: true, done: 0, total: 0, report: evalState.report, error: '' };
          enqueue(async () => {
            try {
              const rep = await runEval(deps.port, (d, t) => {
                evalState.done = d;
                evalState.total = t;
              });
              evalState = { running: false, done: evalState.total, total: evalState.total, report: rep, error: '' };
            } catch (e) {
              evalState = { ...evalState, running: false, error: String((e as Error).message) };
            }
          });
        }
        return json(res, 200, evalState);
      }
      const file = p === '/' ? 'index.html' : p.replace(/^\/+/, '');
      const full = path.join(PUBLIC, file);
      if (full.startsWith(PUBLIC) && fs.existsSync(full) && fs.statSync(full).isFile()) {
        res.writeHead(200, { 'content-type': TYPES[path.extname(full)] ?? 'application/octet-stream' });
        return res.end(fs.readFileSync(full));
      }
      json(res, 404, { error: 'not found' });
    } catch (e) {
      json(res, 400, { error: String((e as Error).message) });
    }
  });
  const listen = (port: number, host: string) =>
    new Promise<number>((resolve) => {
      server.listen(port, host, () => {
        deps.port = (server.address() as { port: number }).port;
        resolve(deps.port);
      });
    });
  return { server, cache, listen, close: async () => { server.close(); await closeBrowser(); } };
}

if (require.main === module) {
  const port = Number(process.env.PORT ?? 8080);
  const app = createServer(process.env.CACHE_FILE ?? path.join(process.env.DATA_DIR ?? '/tmp', 'plan-cache.json'));
  app.listen(port, '0.0.0.0').then(() => console.log(`plain-english-ui-checker on :${port}`));
  const bye = () => process.exit(0);
  process.on('SIGTERM', bye);
  process.on('SIGINT', bye);
}
