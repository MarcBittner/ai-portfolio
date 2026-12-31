import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import type { IncomingMessage, ServerResponse } from 'node:http';
import { decide, run } from './agent.ts';
import { CASES, EXPORTS, OWN } from './clients.ts';
import { evaluate } from './evals.ts';
import { ingest, roster, settle } from './ingest.ts';
import { CHECKS, GUARDS, TOOLS } from './parts.ts';
import { reuse } from './reuse.ts';
import { readSettings } from './settings.ts';
import { Fault, Store } from './store.ts';
import type { ClientId, Step } from './types.ts';
import { accept } from './ws.ts';

const FILES: Record<string, [string, string]> = {
  '/': ['index.html', 'text/html; charset=utf-8'],
  '/app.js': ['app.js', 'text/javascript; charset=utf-8'],
  '/style.css': ['style.css', 'text/css; charset=utf-8'],
};
const MAX_SESSIONS = 60;
export const MAX_TEXT = 300;

export function makeServer({ pace = 220 } = {}) {
  const sessions = new Map<string, { store: Store; busy: boolean; messages: number }>();
  const pages = Object.fromEntries(Object.entries(FILES).map(([url, [f, type]]) => [url, { body: readFileSync(new URL(`../public/${f}`, import.meta.url)), type }]));

  const sidOf = (req: IncomingMessage) => /(?:^|;\s*)sid=([0-9a-f-]{36})/.exec(req.headers.cookie ?? '')?.[1];
  const sessionOf = (sid: string | undefined) => {
    const s = sid ? sessions.get(sid) : undefined;
    if (s) { sessions.delete(sid!); sessions.set(sid!, s); }
    return s;
  };
  const create = () => {
    const sid = randomUUID();
    const s = { store: new Store(), busy: false, messages: 0 };
    sessions.set(sid, s);
    if (sessions.size > MAX_SESSIONS) {
      const [old, gone] = sessions.entries().next().value!;
      gone.store.db.close();
      sessions.delete(old);
    }
    return { sid, s };
  };

  const state = (store: Store) => {
    const view = (id: ClientId) => {
      const c = store.clients[id];
      if (!c) return null;
      return {
        settings: c.settings, own: OWN[id], ingested: c.ingested, rows: c.rows, members: roster(c.rows),
        released: c.released?.version ?? null, version: c.version, export: EXPORTS[id],
        approvals: store.all("SELECT id, member, tool, args FROM approval WHERE client=? AND status='open'", id),
        sent: store.all('SELECT member, channel, body FROM outbox WHERE client=?', id),
      };
    };
    const { gym, spa } = store.clients;
    return {
      gym: view('gym'), spa: view('spa'), reuse: spa ? reuse(gym.settings, spa.settings) : null,
      cache: { hits: store.cache.hits, misses: store.cache.misses },
      audit: store.all<{ n: number }>('SELECT count(*) n FROM audit')[0]!.n,
      parts: { tools: TOOLS, guards: GUARDS, checks: CHECKS }, cases: CASES, maxText: MAX_TEXT,
    };
  };

  const clientOf = (v: unknown): ClientId => {
    if (v !== 'gym' && v !== 'spa') throw new Fault('client', 'is gym or spa');
    return v;
  };

  const actions: Record<string, (store: Store, body: any) => object> = {
    ingest: (store, b) => ({ result: ingest(store, clientOf(b.client)) }),
    settle: (store, b) => ({ row: settle(store, clientOf(b.client), Number(b.row), String(b.choice)) }),
    'start-second': (store) => {
      store.startSpa();
      store.log('spa', 'staff', 'client_started_from_parts', { from: 'gym' });
      return {};
    },
    settings: (store, b) => {
      const id = clientOf(b.client);
      const c = store.client(id);
      const next = readSettings(b.settings);
      const reread = c.ingested && JSON.stringify([next.columns, next.plans]) !== JSON.stringify([c.settings.columns, c.settings.plans]);
      c.settings = next;
      c.version++;
      store.log(id, 'staff', 'settings_saved', next);
      if (reread) ingest(store, id);
      return { reread };
    },
    evals: (store, b) => {
      const id = clientOf(b.client);
      const c = store.client(id);
      const results = evaluate(id, c.settings, c.released?.settings ?? null);
      const failed = results.filter((r) => !r.pass);
      if (!failed.length) c.released = { version: c.version, settings: structuredClone(c.settings) };
      store.log(id, 'release_gate', failed.length ? 'release_stopped' : 'released', {
        version: c.version, cases: results.length, failed: failed.map((r) => ({ case: r.id, settings: r.cause })),
      });
      return { results, stopped: failed.length > 0 };
    },
  };

  const send = (res: ServerResponse, code: number, body: string | Buffer, type: string, extra: Record<string, string> = {}) => {
    res.writeHead(code, {
      'content-type': type, 'cache-control': 'private, no-store', 'x-content-type-options': 'nosniff', 'referrer-policy': 'no-referrer',
      'content-security-policy': "default-src 'self'; frame-ancestors 'none'", ...extra,
    });
    res.end(body);
  };
  const json = (res: ServerResponse, code: number, v: unknown, extra?: Record<string, string>) => send(res, code, JSON.stringify(v), 'application/json', extra);

  const server = createServer((req, res) => {
    const url = (req.url ?? '/').split('?')[0]!;
    if (url === '/health') return json(res, 200, { ok: true });
    const page = pages[url];
    if (page && req.method === 'GET') return send(res, 200, page.body, page.type);
    let s = sessionOf(sidOf(req));
    const extra: Record<string, string> = {};
    if (!s) {
      const made = create();
      s = made.s;
      extra['set-cookie'] = `sid=${made.sid}; Path=/; HttpOnly; SameSite=Strict`;
    }
    const { store } = s;
    if (req.method === 'GET' && url === '/api/state') return json(res, 200, state(store), extra);
    if (req.method === 'GET' && url === '/api/audit.jsonl')
      return send(res, 200, store.auditLines(), 'application/x-ndjson', { ...extra, 'content-disposition': 'attachment; filename="audit.jsonl"' });
    const name = url.replace(/^\/api\//, '');
    if (req.method !== 'POST' || !(name === 'reset' || Object.hasOwn(actions, name))) return json(res, 404, { error: 'not found' });
    if (!req.headers['content-type']?.startsWith('application/json')) return json(res, 415, { field: 'content-type', error: 'send JSON' });
    let raw = '';
    req.on('data', (d) => {
      raw += d;
      if (raw.length > 8000) req.destroy();
    });
    req.on('end', () => {
      try {
        if (name === 'reset') {
          s.store.db.close();
          s.store = new Store();
          s.messages = 0;
          return json(res, 200, { state: state(s.store) }, extra);
        }
        const body = JSON.parse(raw || '{}') ?? {};
        const out = actions[name]!(store, body);
        json(res, 200, { ...out, state: state(store) }, extra);
      } catch (e) {
        if (e instanceof Fault) return json(res, 400, { field: e.field, error: e.message }, extra);
        if (e instanceof SyntaxError) return json(res, 400, { field: 'body', error: 'is not JSON' }, extra);
        console.error(e);
        json(res, 500, { error: 'failed' }, extra);
      }
    });
  });

  server.on('upgrade', (req, socket) => {
    const s = sessionOf(sidOf(req));
    if (req.url !== '/ws' || !s) return void socket.destroy();
    accept(req, socket, async (text, out) => {
      try {
        if (s.busy) throw new Fault('text', 'wait for the current answer to finish');
        if (++s.messages > 200) throw new Fault('text', 'this visit has used its 200 messages; press Start over');
        const m = JSON.parse(text);
        const client = clientOf(m.client);
        let steps: Step[];
        if (m.type === 'decide') steps = decide(s.store, client, Number(m.id), m.yes === true);
        else {
          const said = typeof m.text === 'string' ? m.text.trim() : '';
          if (!said || said.length > MAX_TEXT) throw new Fault('text', `needs 1 to ${MAX_TEXT} characters`);
          if (!s.store.client(client).ingested) throw new Fault('client', "read the client's export first");
          steps = run(s.store, client, Number(m.member), said).steps;
        }
        s.busy = true;
        for (const step of steps) {
          out({ type: 'step', step });
          if (pace) await new Promise((r) => setTimeout(r, pace));
        }
        out({ type: 'end', state: state(s.store) });
        s.busy = false;
      } catch (e) {
        s.busy = false;
        if (!(e instanceof Fault || e instanceof SyntaxError)) console.error(e);
        out({ type: 'error', field: e instanceof Fault ? e.field : 'body', error: e instanceof Fault ? e.message : 'could not read that' });
      }
    });
  });
  return server;
}
