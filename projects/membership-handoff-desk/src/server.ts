import { randomUUID } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { createServer, type IncomingMessage, type ServerResponse } from 'node:http';
import { extname, join, resolve, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { draftRules, type Draft } from './draft.js';
import { DESTINATIONS, type Destination, type Rules } from './domain.js';
import { ingest, newWorkspace, reconcile, release, repair, replayDead, retry, type Fault, type Workspace } from './pipeline.js';
import { impact, standing } from './standing.js';
import { sendTraffic } from './traffic.js';

type Session = Workspace & { draft: (Draft & { id: string; revision: number }) | null };

const sessions = new Map<string, Session>();
const WEB = resolve(fileURLToPath(new URL('../web', import.meta.url)));
const MIME: Record<string, string> = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css' };

function session(id: string): Session {
  let s = sessions.get(id);
  if (!s) {
    s = { ...newWorkspace(), draft: null };
    if (sessions.size >= 200) sessions.delete(sessions.keys().next().value!);
  } else sessions.delete(id);
  sessions.set(id, s);
  return s;
}

export function view(s: Session) {
  return {
    rules: s.rules,
    members: s.members.map((m) => ({
      ...m,
      ...standing(m, s.rules),
      waiting: [
        ...s.held.filter((h) => h.event.member === m.id).map((h) => `${h.event.type} held`),
        ...s.deliveries
          .filter((d) => d.status !== 'delivered' && s.events.find((e) => e.id === d.event)?.member === m.id)
          .map((d) => `${d.to} ${d.status === 'dead' ? 'failed' : 'retrying'}`),
      ],
    })),
    held: s.held,
    log: s.log,
    deliveries: s.deliveries.filter((d) => d.status !== 'delivered'),
    faults: s.faults,
    completeness: reconcile(s),
    draft: s.draft && { ...s.draft, impact: impact(s.members, s.rules, { ...s.rules, ...s.draft.patch }) },
    trafficSent: s.trafficSent,
  };
}

async function body(req: IncomingMessage): Promise<string> {
  let text = '';
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 4000) throw new Error('too large');
  }
  return text;
}

const send = (res: ServerResponse, status: number, data: unknown) => {
  res.writeHead(status, { 'content-type': 'application/json', 'cache-control': 'no-store' });
  res.end(JSON.stringify(data));
};

async function api(req: IncomingMessage, res: ServerResponse, path: string) {
  const raw = req.headers['x-workspace'];
  const id = typeof raw === 'string' && /^[\w-]{8,64}$/.test(raw) ? raw : null;
  if (!id) return send(res, 400, { error: 'x-workspace header required' });
  if (req.method === 'GET' && path === '/api/state') return send(res, 200, view(session(id)));
  if (req.method !== 'POST') return send(res, 405, { error: 'method not allowed' });
  const text = await body(req);
  const s = session(id);
  if (path === '/api/webhooks') {
    const signature = String(req.headers['x-signature'] ?? '');
    const result = ingest(s, text, signature);
    return send(res, result.outcome === 'rejected' ? 422 : 200, result);
  }
  let input: Record<string, unknown>;
  try {
    input = JSON.parse(text || '{}') as Record<string, unknown>;
  } catch {
    return send(res, 400, { error: 'body is not JSON' });
  }
  switch (path) {
    case '/api/traffic': sendTraffic(s); break;
    case '/api/retry': retry(s); break;
    case '/api/replay': replayDead(s); break;
    case '/api/repair': repair(s); break;
    case '/api/reset': sessions.delete(id); return send(res, 200, view(session(id)));
    case '/api/fault': {
      const { to, fault } = input as { to: Destination; fault: Fault };
      if (!DESTINATIONS.includes(to) || !['ok', 'timeout', 'silent_drop'].includes(fault)) {
        return send(res, 422, { error: 'unknown system or fault' });
      }
      s.faults[to] = fault;
      break;
    }
    case '/api/answer': {
      const { rule, value } = input as { rule: keyof Rules; value: string };
      const allowed = (rule === 'lapsedExam' && ['certify', 'require_renewal'].includes(value))
        || (rule === 'doubleRenewal' && ['extend', 'refund'].includes(value));
      if (!allowed) return send(res, 422, { error: 'unknown answer' });
      Object.assign(s.rules, { [rule]: value });
      s.revision += 1;
      release(s);
      break;
    }
    case '/api/draft': {
      const request = typeof input.request === 'string' ? input.request.trim() : '';
      if (!request || request.length > 500) return send(res, 422, { error: 'write a request of up to 500 characters' });
      const draft = await draftRules(request, s.rules, id);
      s.draft = { ...draft, id: randomUUID(), revision: s.revision };
      break;
    }
    case '/api/apply': {
      if (!s.draft || input.id !== s.draft.id || s.draft.revision !== s.revision) {
        return send(res, 409, { error: 'the rules changed since this preview; draft it again' });
      }
      Object.assign(s.rules, s.draft.patch);
      s.revision += 1;
      s.draft = null;
      release(s);
      break;
    }
    default: return send(res, 404, { error: 'not found' });
  }
  return send(res, 200, view(s));
}

async function handle(req: IncomingMessage, res: ServerResponse) {
  const path = new URL(req.url ?? '/', 'http://x').pathname;
  if (path === '/health') return send(res, 200, { status: 'ok' });
  if (path.startsWith('/api/')) return api(req, res, path);
  const file = join(WEB, path === '/' ? 'index.html' : path);
  if (!file.startsWith(WEB + sep)) return send(res, 404, { error: 'not found' });
  try {
    const data = await readFile(file);
    res.writeHead(200, { 'content-type': MIME[extname(file)] ?? 'application/octet-stream' });
    res.end(data);
  } catch {
    send(res, 404, { error: 'not found' });
  }
}

export const server = () => createServer((req, res) => {
  handle(req, res).catch((e: Error) => {
    if (!res.headersSent) send(res, e.message === 'too large' ? 413 : 500, { error: e.message === 'too large' ? e.message : 'server error' });
  });
});

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  server().listen(Number(process.env.PORT ?? 8080), '0.0.0.0');
}
