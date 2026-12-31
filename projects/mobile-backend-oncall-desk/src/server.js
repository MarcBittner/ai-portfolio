import { createServer } from 'node:http';
import { randomBytes } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { cleanRules, TODAY, RULE_LIMITS } from './limiter.js';
import { run, BALANCE_SYSTEM } from './evening.js';
import * as deletion from './deletion.js';
import { check, CHANGES, APPS } from './contract.js';
import { note } from './note.js';

const MAX_SESSIONS = 300;
const MAX_BODY = 4096;
const FILES = { '/': ['index.html', 'text/html'], '/app.js': ['app.js', 'text/javascript'], '/style.css': ['style.css', 'text/css'] };
const HEADERS = {
  'Content-Security-Policy': "default-src 'self'; img-src data:; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'no-referrer',
  'Cache-Control': 'private, no-store',
};

export function app() {
  const sessions = new Map();
  const statics = new Map();

  function session(req, res) {
    let id = /(?:^|;\s*)sid=([a-f0-9]{24})/.exec(req.headers.cookie ?? '')?.[1];
    let s = id && sessions.get(id);
    if (s) sessions.delete(id);
    else {
      id = randomBytes(12).toString('hex');
      s = { runs: [], deletion: null, contract: null };
      res.setHeader('Set-Cookie', `sid=${id}; Path=/; HttpOnly; SameSite=Lax`);
    }
    sessions.set(id, s);
    if (sessions.size > MAX_SESSIONS) sessions.delete(sessions.keys().next().value);
    return s;
  }

  const send = (res, status, body, type = 'application/json') => {
    res.writeHead(status, { ...HEADERS, 'Content-Type': `${type}; charset=utf-8` });
    res.end(type === 'application/json' ? JSON.stringify(body) : body);
  };

  async function readJson(req) {
    if (!String(req.headers['content-type']).startsWith('application/json')) throw new RangeError('content-type: application/json is needed');
    const chunks = [];
    let size = 0;
    for await (const c of req) {
      size += c.length;
      if (size > MAX_BODY) throw new RangeError('body: too large');
      chunks.push(c);
    }
    const data = JSON.parse(Buffer.concat(chunks).toString('utf8') || '{}');
    if (!data || typeof data !== 'object') throw new RangeError('body: an object is needed');
    return data;
  }

  const state = (s) => ({
    runs: s.runs.slice(-2),
    deletion: s.deletion && deletion.view(s.deletion),
    contract: s.contract,
    note: note(s),
  });

  const routes = {
    'GET /api/start': (s) => ({ today: TODAY, limits: RULE_LIMITS, balanceSystem: BALANCE_SYSTEM, changes: Object.entries(CHANGES).map(([id, c]) => ({ id, label: c.label })), apps: APPS, ...state(s) }),
    'POST /api/run': (s, body) => {
      const result = run(cleanRules(body.rules));
      // The first run of the visit stays for comparison; after it only the latest two.
      s.runs = s.runs.length < 3 ? [...s.runs, result] : [s.runs[0], s.runs[2], result];
      return state(s);
    },
    'POST /api/deletion': (s) => {
      s.deletion = deletion.newRequest();
      return state(s);
    },
    'POST /api/deletion/round': (s) => {
      s.deletion ??= deletion.newRequest();
      deletion.advance(s.deletion);
      return state(s);
    },
    'POST /api/contract': (s, body) => {
      s.contract = check(body.change, body.keepOld === true);
      return state(s);
    },
    'POST /api/reset': (s) => {
      Object.assign(s, { runs: [], deletion: null, contract: null });
      return state(s);
    },
  };

  return createServer(async (req, res) => {
    try {
      const path = req.url.split('?')[0];
      if (path === '/health') return send(res, 200, { ok: true });
      const file = (req.method === 'GET' || req.method === 'HEAD') && Object.hasOwn(FILES, path) && FILES[path];
      if (file) {
        if (!statics.has(path)) statics.set(path, await readFile(new URL(`../public/${file[0]}`, import.meta.url)));
        return send(res, 200, statics.get(path), file[1]);
      }
      if (req.method === 'GET' && path === '/api/proof') {
        const s = session(req, res);
        const paper = s.deletion && deletion.proofPaper(s.deletion);
        if (!paper) return send(res, 409, { error: 'The request is still open: no proof paper yet.' });
        res.setHeader('Content-Disposition', `attachment; filename="${s.deletion.id}.txt"`);
        return send(res, 200, paper, 'text/plain');
      }
      const key = `${req.method} ${path}`;
      if (!Object.hasOwn(routes, key)) return send(res, 404, { error: 'Not found.' });
      const body = req.method === 'POST' ? await readJson(req) : {};
      return send(res, 200, routes[key](session(req, res), body));
    } catch (err) {
      if (err instanceof RangeError || err instanceof SyntaxError) return send(res, 400, { error: err instanceof SyntaxError ? 'body: not JSON' : err.message });
      console.error(err);
      return send(res, 500, { error: 'The server failed.' });
    }
  });
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const server = app().listen(Number(process.env.PORT ?? 8080), '0.0.0.0');
  process.on('SIGTERM', () => server.close(() => process.exit(0)));
  server.on('listening', () => console.log(`listening on ${server.address().port}`));
}
