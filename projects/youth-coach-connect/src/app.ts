import { createServer, type IncomingMessage, type ServerResponse } from 'node:http';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { newDesk, record, reply, setRelease, snapshot, submit, ValidationError, type Desk } from './core';

const MAX_DESKS = 500;
const FILES: Record<string, string> = { '/': 'index.html', '/app.js': 'app.js' };
const TYPES: Record<string, string> = { 'index.html': 'text/html; charset=utf-8', 'app.js': 'text/javascript' };

async function readJson(req: IncomingMessage): Promise<unknown> {
  let raw = '';
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 4000) throw new ValidationError('Body too large.');
  }
  try {
    return JSON.parse(raw || '{}');
  } catch {
    throw new ValidationError('Body is not JSON.');
  }
}

function send(res: ServerResponse, status: number, body: unknown) {
  res.writeHead(status, { 'content-type': 'application/json', 'cache-control': 'no-store' });
  res.end(JSON.stringify(body));
}

export function createApp(publicDir: string) {
  const desks = new Map<string, Desk>();

  function deskFor(req: IncomingMessage): Desk {
    const id = String(req.headers['x-demo-session'] ?? 'shared').slice(0, 60);
    let desk = desks.get(id);
    if (!desk) {
      if (desks.size >= MAX_DESKS) desks.delete(desks.keys().next().value as string);
      desks.set(id, (desk = newDesk()));
    }
    return desk;
  }

  return createServer(async (req, res) => {
    const path = (req.url ?? '/').split('?')[0];
    try {
      if (path === '/health') return send(res, 200, { status: 'ok' });
      if (req.method === 'GET' && FILES[path]) {
        const file = FILES[path];
        res.writeHead(200, { 'content-type': TYPES[file] });
        return res.end(await readFile(join(publicDir, file)));
      }
      const desk = deskFor(req);
      if (req.method === 'GET' && path === '/api/state') return send(res, 200, snapshot(desk));
      if (req.method !== 'POST') return send(res, 404, { error: 'Not found.' });
      if (path === '/api/requests') {
        const started = performance.now();
        const body = await readJson(req);
        try {
          const result = submit(desk, String(req.headers['idempotency-key'] ?? ''), body);
          record(desk, true, Math.round((performance.now() - started) * 10) / 10);
          return send(res, result.duplicate ? 200 : 201, result.request);
        } catch (err) {
          if (err instanceof ValidationError) throw err;
          record(desk, false, Math.round((performance.now() - started) * 10) / 10, (err as Error).message);
          return send(res, 500, { error: 'The server could not save the request.' });
        }
      }
      const replyTo = /^\/api\/requests\/(R-\d+)\/reply$/.exec(path);
      if (replyTo) return send(res, 200, reply(desk, replyTo[1], await readJson(req)));
      if (path === '/api/release') {
        setRelease(desk, ((await readJson(req)) as { release?: unknown }).release);
        return send(res, 200, snapshot(desk));
      }
      if (path === '/api/reset') {
        Object.assign(desk, newDesk());
        return send(res, 200, snapshot(desk));
      }
      return send(res, 404, { error: 'Not found.' });
    } catch (err) {
      if (err instanceof ValidationError) return send(res, 400, { error: err.message });
      console.error(err);
      return send(res, 500, { error: 'Server error.' });
    }
  });
}
