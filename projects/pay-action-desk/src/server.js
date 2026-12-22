import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHandler } from './api.js';
import { openDb } from './db.js';
import { seed } from './seed.js';

const root = fileURLToPath(new URL('../web/dist/web/browser/', import.meta.url));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.ico': 'image/x-icon' };
const SECURITY = {
  'x-content-type-options': 'nosniff',
  'x-frame-options': 'DENY',
  'referrer-policy': 'no-referrer',
  'content-security-policy': "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'",
};

export async function start(port, db) {
  const handler = createHandler({ db });
  const server = createServer(async (req, res) => {
    const path = new URL(req.url, 'http://local').pathname;
    const send = (status, headers, body) => res.writeHead(status, { ...SECURITY, ...headers }).end(body);
    if (path === '/health') return send(200, { 'content-type': 'application/json' }, '{"status":"ok"}');
    if (path.startsWith('/api/')) {
      const chunks = [];
      let size = 0;
      for await (const chunk of req) {
        size += chunk.length;
        if (size > 10_000) return send(413, {}, 'Request too large');
        chunks.push(chunk);
      }
      const result = await handler({
        requestContext: { http: { method: req.method } },
        rawPath: path,
        headers: req.headers,
        body: Buffer.concat(chunks).toString(),
      });
      return send(result.statusCode, result.headers, result.body);
    }
    const file = normalize(join(root, path === '/' ? 'index.html' : path));
    if (!file.startsWith(root)) return send(404, {}, 'Not found');
    try {
      send(200, { 'content-type': MIME[extname(file)] || 'application/octet-stream' }, await readFile(file));
    } catch {
      send(404, {}, 'Not found');
    }
  });
  await new Promise((resolve) => server.listen(port, resolve));
  return server;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const db = await openDb();
  await seed(db, new Date().toISOString().slice(0, 10));
  await start(Number(process.env.PORT) || 8080, db);
  console.log('pay-action-desk listening');
}
