// The HTTP program. Routes are matched on the path exactly as typed, nothing is normalized.
import { randomBytes } from 'node:crypto';
import { createServer, type IncomingMessage, type ServerResponse } from 'node:http';
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { extname, join, relative } from 'node:path';
import { loadTurns, replay } from '../agent/recorded';
import { MILL_MINIMUM, MONTHS, PRICE_STEPS, FABRICS, samplePlan } from '../core/data';
import * as ledger from '../core/ledger';
import { applyChanges, figures, review, show, unitCost } from '../core/rules';
import { TASKS } from '../core/tasks';
import type { Field } from '../core/types';
import { READY, type ChangeView, type State } from '../core/view';
import { cost, runEvals } from './evals';

const MAX_SESSIONS = 500;
const MAX_BODY = 2048;

interface Visitor {
  session: ledger.Session;
  role: ledger.Role;
  run: { toolCalls: number; cost: number; withSentence: boolean };
}

const fresh = (): Visitor => ({
  session: ledger.newSession(),
  role: 'merchandiser',
  run: { toolCalls: 0, cost: 0, withSentence: false },
});

const FIELD_LABEL = { price: 'Price', fabric: 'Fabric', month: 'Delivery month' } as const;

export function view(v: Visitor): State {
  const s = v.session;
  const req = s.current;
  const states: ReturnType<typeof review> = req ? review(s.plan, req.changes, req.answers) : new Map();
  const changes: ChangeView[] = (req?.changes ?? []).map((c) => {
    const item = s.plan[c.item - 1]!;
    const answered = req!.answers[c.id];
    const r = states.get(c.id);
    const state = (req!.undone ? 'undone' : (answered ?? r!.state)) as ChangeView['state'];
    const partners = r?.state === 'needs' ? req!.changes.filter((o) => r.with.includes(o.id)) : [];
    return {
      id: c.id,
      item: c.item,
      name: item.name,
      field: FIELD_LABEL[c.field],
      from: show(c.field, c.from),
      to: show(c.field, c.to),
      reason: c.reason,
      state,
      with: [...new Set(partners.map((p) => p.item))],
      why: state === 'blocked' && r?.state === 'blocked' ? r.why : '',
      then: state === 'ok' || state === 'needs' ? figures(applyChanges(s.plan, [c, ...partners])) : null,
    };
  });
  const preview = req && !req.undone && s.writes.some((w) => w.by === req.id) ? ledger.previewUndo(s, req.id) : null;
  return {
    role: v.role,
    sample: ledger.isSample(s),
    sampleFigures: figures(samplePlan()),
    figures: figures(s.plan),
    items: s.plan.map((i) => ({
      n: i.n,
      name: i.name,
      group: i.group,
      price: i.price,
      cost: unitCost(i),
      fabric: i.fabric,
      month: i.month,
      pieces: i.pieces,
      locked: i.ordered,
      note: i.remark ?? '',
      version: i.version,
      fabricChoices: FABRICS.filter((f) => f.groups.includes(i.group)).map((f) => f.name),
    })),
    request: req ? { id: req.id, text: req.text, kind: req.kind, say: req.say, undone: req.undone, changes, ...v.run } : null,
    undo: preview
      ? { kept: preview.kept, blocked: preview.blocked, back: preview.back.map((c) => ledger.describe(s, c)) }
      : null,
    record: s.record,
    months: MONTHS,
    priceSteps: PRICE_STEPS,
    mill: MILL_MINIMUM,
  };
}

type Body = Record<string, unknown>;
type Handler = (v: Visitor, body: Body) => Promise<ledger.Result> | ledger.Result;

const bad = (error: string): ledger.Result => ({ ok: false, status: 422, error });
const int = (x: unknown) => (Number.isInteger(x) ? (x as number) : -1);

export function actions(recordings: string): Record<string, Handler> {
  return {
    '/api/ask': async (v, body) => {
      const task = TASKS.find((t) => t.id === body.request && READY.includes(t.id));
      if (!task || typeof body.withSentence !== 'boolean') return bad('Pick one of the ready requests.');
      const run = await replay(loadTurns(recordings, task, body.withSentence), task, body.withSentence);
      // The recording fits the sample plan only.
      if (!ledger.isSample(v.session)) ledger.restore(v.session);
      v.run = { toolCalls: run.toolCalls, cost: cost(run), withSentence: body.withSentence };
      return ledger.ask(v.session, { text: task.ask, who: v.role, changes: run.changes, kind: run.kind, say: run.say });
    },
    '/api/decide': (v, body) => {
      if (body.answer !== 'yes' && body.answer !== 'no') return bad('Answer yes or no.');
      const versions = typeof body.versions === 'object' && body.versions ? (body.versions as Record<number, number>) : {};
      return ledger.decide(v.session, { change: int(body.change), request: int(body.request), answer: body.answer, role: v.role, versions });
    },
    '/api/edit': (v, body) => {
      const field = String(body.field) as Field;
      if (!['price', 'fabric', 'month'].includes(field)) return bad('There is no such field.');
      const value = field === 'fabric' ? String(body.value).slice(0, 40) : int(body.value);
      return ledger.edit(v.session, { item: int(body.item), field, value, version: int(body.version), role: v.role });
    },
    '/api/undo': (v, body) => ledger.undo(v.session, { request: int(body.request), role: v.role }),
    '/api/role': (v, body) => {
      if (body.role !== 'merchandiser' && body.role !== 'pricing') return bad('There is no such person.');
      v.role = body.role;
      return { ok: true };
    },
    '/api/reset': (v) => {
      Object.assign(v, fresh());
      return { ok: true };
    },
  };
}

const TYPES: Record<string, string> = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.svg': 'image/svg+xml',
};

function staticFiles(dir: string) {
  const files = new Map<string, { type: string; body: Buffer }>();
  const walk = (d: string) => {
    for (const name of existsSync(d) ? readdirSync(d) : []) {
      const path = join(d, name);
      if (statSync(path).isDirectory()) walk(path);
      else files.set(`/${relative(dir, path)}`, { type: TYPES[extname(name)] ?? 'application/octet-stream', body: readFileSync(path) });
    }
  };
  walk(dir);
  const index = files.get('/index.html');
  if (index) files.set('/', index);
  return files;
}

const readBody = (req: IncomingMessage) =>
  new Promise<string | null>((resolve) => {
    let text = '';
    let tooLong = false;
    req.on('data', (d) => {
      if (tooLong) return;
      text += d;
      if (text.length > MAX_BODY) tooLong = true;
    });
    req.on('end', () => resolve(tooLong ? null : text));
    req.on('error', () => resolve(null));
  });

export async function createApp(options: { recordings: string; web: string }) {
  const evals = await runEvals(options.recordings);
  const posts = actions(options.recordings);
  const files = staticFiles(options.web);
  const visitors = new Map<string, Visitor>();

  const visitor = (req: IncomingMessage, res: ServerResponse) => {
    let id = /(?:^|;\s*)sid=([a-f0-9]{32})/.exec(req.headers.cookie ?? '')?.[1];
    let v = id ? visitors.get(id) : undefined;
    if (!v) {
      id = randomBytes(16).toString('hex');
      v = fresh();
      res.setHeader('set-cookie', `sid=${id}; Path=/; HttpOnly; SameSite=Lax`);
    }
    // Map order is age: the least recently used visitor is dropped first.
    visitors.delete(id!);
    visitors.set(id!, v);
    if (visitors.size > MAX_SESSIONS) visitors.delete(visitors.keys().next().value!);
    return v;
  };

  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { 'content-type': 'application/json', 'cache-control': 'no-store' });
    res.end(JSON.stringify(body));
  };

  const handle = async (req: IncomingMessage, res: ServerResponse) => {
    const path = (req.url ?? '/').split('?')[0]!;
    res.setHeader('x-content-type-options', 'nosniff');
    if (req.method === 'GET') {
      if (path === '/health') return send(res, 200, { ok: true });
      if (path === '/api/state') return send(res, 200, view(visitor(req, res)));
      if (path === '/api/evals') return send(res, 200, evals);
      const file = files.get(path);
      if (!file) return send(res, 404, { error: 'Not found.' });
      res.writeHead(200, { 'content-type': file.type });
      return res.end(file.body);
    }
    const action = req.method === 'POST' && Object.hasOwn(posts, path) ? posts[path] : undefined;
    if (!action) return send(res, 404, { error: 'Not found.' });
    if (!req.headers['content-type']?.startsWith('application/json')) return send(res, 415, { error: 'Send JSON.' });
    const text = await readBody(req);
    if (text === null) return send(res, 413, { error: 'Too long.' });
    let body: unknown;
    try {
      body = JSON.parse(text || '{}');
    } catch {
      return send(res, 400, { error: 'That is not JSON.' });
    }
    if (typeof body !== 'object' || body === null) return send(res, 400, { error: 'Send a JSON object.' });
    const v = visitor(req, res);
    const result = await action(v, body as Body);
    return result.ok
      ? send(res, 200, { state: view(v) })
      : send(res, result.status, { error: result.error, state: view(v) });
  };

  return createServer((req, res) => {
    handle(req, res).catch((error) => {
      console.error(error);
      if (!res.headersSent) send(res, 500, { error: 'Something went wrong here.' });
    });
  });
}
