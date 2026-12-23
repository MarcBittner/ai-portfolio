import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { audit, brief } from './audit.js';
import { checkJsonLd } from './jsonld.js';

const PUBLIC = new URL('../public/', import.meta.url);
const FILES = { '/': ['index.html', 'text/html'], '/app.js': ['app.js', 'text/javascript'], '/style.css': ['style.css', 'text/css'] };
const LIMIT = 20_000;

function send(res, status, body, type = 'application/json') {
  res.writeHead(status, { 'content-type': `${type}; charset=utf-8`, 'x-content-type-options': 'nosniff' });
  res.end(type === 'application/json' ? JSON.stringify(body) : body);
}

async function readJson(req) {
  let text = '';
  for await (const chunk of req) {
    text += chunk;
    if (text.length > LIMIT) throw new Error('Request is too large.');
  }
  const body = JSON.parse(text || '{}');
  if (!body || typeof body !== 'object') throw new Error('Expected a JSON object.');
  return body;
}

const options = (body) => ({
  robots: typeof body.robots === 'string' ? body.robots : undefined,
  serverRender: body.serverRender === true,
});

const ROUTES = {
  '/api/audit': (body) => audit(options(body)),
  '/api/brief': (body) => {
    const text = brief(String(body.id), options(body));
    return text && { text };
  },
  '/api/jsonld': (body) => checkJsonLd(String(body.text ?? '')),
};

export function app() {
  return createServer(async (req, res) => {
    const path = req.url.split('?')[0];
    if (path === '/health') return send(res, 200, { ok: true });
    if (req.method === 'GET' && Object.hasOwn(FILES, path)) {
      const [file, type] = FILES[path];
      return send(res, 200, await readFile(new URL(file, PUBLIC)), type);
    }
    if (req.method !== 'POST' || !Object.hasOwn(ROUTES, path)) return send(res, 404, { error: 'Not found.' });
    try {
      const out = ROUTES[path](await readJson(req));
      return out ? send(res, 200, out) : send(res, 404, { error: 'Unknown question.' });
    } catch (e) {
      return send(res, 400, { error: e.message });
    }
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const server = app().listen(Number(process.env.PORT) || 8080, '0.0.0.0');
  for (const signal of ['SIGTERM', 'SIGINT']) process.on(signal, () => server.close(() => process.exit(0)));
}
