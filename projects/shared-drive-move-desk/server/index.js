'use strict';
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const sample = require('./sample');
const { FILES, SCRIPT_DIR } = require('./google');
const { createDesk } = require('./desk');

const WEB = path.join(__dirname, '..', 'web');
const STATIC = { '/': ['index.html', 'text/html'], '/app.js': ['app.js', 'text/javascript'], '/style.css': ['style.css', 'text/css'] };

function send(res, status, body, type = 'application/json') {
  res.writeHead(status, { 'content-type': `${type}; charset=utf-8`, 'cache-control': 'no-store', 'x-content-type-options': 'nosniff' });
  res.end(type === 'application/json' ? JSON.stringify(body) : body);
}

function readJson(req) {
  return new Promise((resolve, reject) => {
    let raw = '';
    req.on('data', (chunk) => {
      raw += chunk;
      if (raw.length > 10000) { reject(Object.assign(new Error('Request too large'), { status: 413 })); req.destroy(); }
    });
    req.on('end', () => {
      try { resolve(JSON.parse(raw || '{}') || {}); } catch { reject(Object.assign(new Error('Not JSON'), { status: 400 })); }
    });
    req.on('error', reject);
  });
}

function createServer(desk = createDesk()) {
  const get = {
    '/health': () => ({ status: 'ok' }),
    '/api/state': () => desk.state(),
    '/api/parity': () => ({ cases: desk.parity(), powerFx: sample.powerFx }),
    '/api/source': () => Object.fromEntries(FILES.map((f) => [f, fs.readFileSync(path.join(SCRIPT_DIR, f), 'utf8')])),
  };
  const post = {
    '/api/reset': () => desk.reset(),
    '/api/decide': (b) => desk.decide(String(b.id), String(b.choice)),
    '/api/run': () => desk.run(),
    '/api/fix': (b) => desk.fix(String(b.id)),
    '/api/request': (b) => desk.request(b),
  };
  return http.createServer(async (req, res) => {
    const url = req.url.split('?')[0];
    try {
      if ((req.method === 'GET' || req.method === 'HEAD') && Object.hasOwn(STATIC, url)) {
        const [file, type] = STATIC[url];
        return send(res, 200, fs.readFileSync(path.join(WEB, file)), type);
      }
      const table = req.method === 'POST' ? post : get;
      if (!Object.hasOwn(table, url)) return send(res, 404, { error: 'Not found' });
      const body = req.method === 'POST' ? await readJson(req) : undefined;
      return send(res, 200, table[url](body));
    } catch (e) {
      if (!e.status) console.error(e);
      return send(res, e.status || 500, { error: e.status ? e.message : 'Something went wrong' });
    }
  });
}

if (require.main === module) {
  const port = Number(process.env.PORT) || 8080;
  createServer().listen(port, '0.0.0.0', () => console.log(`listening on ${port}`));
  process.on('SIGTERM', () => process.exit(0));
}

module.exports = { createServer };
