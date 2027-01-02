import { createServer, type IncomingMessage, type Server, type ServerResponse } from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, join, normalize, sep } from 'node:path';
import { answer } from './api.js';
import type { Store } from './store.js';

const TYPES: Record<string, string> = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml' };
const LIMIT = 8 * 1024;

const json = (res: ServerResponse, status: number, body: unknown) => {
  res.writeHead(status, { 'content-type': 'application/json', 'cache-control': 'no-store' });
  res.end(JSON.stringify(body));
};

async function read(req: IncomingMessage): Promise<string | null> {
  let text = '';
  for await (const chunk of req) {
    text += chunk;
    if (text.length > LIMIT) return null;
  }
  return text;
}

export function app(store: Store, webDir: string): Server {
  return createServer(async (req, res) => {
    try {
      const path = (req.url ?? '/').split('?')[0]!;
      if (path === '/health') return json(res, 200, { ok: true });
      if (path === '/graphql') {
        if (req.method !== 'POST') return json(res, 405, { errors: [{ message: 'Use POST.' }] });
        const text = await read(req);
        if (text === null) return json(res, 413, { errors: [{ message: 'The request is too long.' }] });
        let body: unknown;
        try {
          body = JSON.parse(text);
        } catch {
          return json(res, 400, { errors: [{ message: 'Send JSON.' }] });
        }
        return json(res, 200, await answer(store, body));
      }
      const file = normalize(join(webDir, path === '/' ? 'index.html' : path));
      if (req.method !== 'GET' || !file.startsWith(normalize(webDir) + sep)) return json(res, 404, { error: 'Not found' });
      const bytes = await readFile(file).catch(() => null);
      if (!bytes) return json(res, 404, { error: 'Not found' });
      res.writeHead(200, { 'content-type': TYPES[extname(file)] ?? 'application/octet-stream', 'x-content-type-options': 'nosniff' });
      res.end(bytes);
    } catch (error) {
      console.error(error);
      json(res, 500, { errors: [{ message: 'Something went wrong here. Press the button again.' }] });
    }
  });
}
