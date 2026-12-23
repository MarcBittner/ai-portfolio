import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { RELEASES, SCRIPTS, SYSTEMS, USERS, acceptance, createInstance, isoIn, performance } from './app.js';
import { check } from './standards.js';

const FILES = {
  '/': ['index.html', 'text/html'],
  '/main.js': ['main.js', 'text/javascript'],
  '/style.css': ['style.css', 'text/css'],
};

export function createApp() {
  const sessions = new Map();

  function session(id, release) {
    if (!sessions.has(id)) {
      if (sessions.size >= 100) sessions.delete(sessions.keys().next().value);
      sessions.set(id, createInstance(release));
    }
    return sessions.get(id);
  }

  function api(path, body) {
    const id = String(body.session ?? 'shared').slice(0, 40);
    const user = USERS.some((u) => u.sys_id === body.user) ? body.user : 'dana';
    if (path === '/api/reset') {
      sessions.delete(id);
      return session(id, RELEASES.includes(body.release) ? body.release : '1.0').view(user);
    }
    if (path === '/api/acceptance') return { cases: acceptance() };
    if (path === '/api/performance') return { runs: performance(body.size === 20000 ? 20000 : 2000) };
    if (path === '/api/standards') {
      return { findings: check(String(body.code ?? '').slice(0, 20000), String(body.kind)) };
    }
    const app = session(id, '1.0');
    if (path === '/api/state') {
      app.state.messages = [];
      return app.view(user);
    }
    app.state.identityDown = Boolean(body.identityDown);
    let result;
    if (path === '/api/submit') result = app.submit(user, body.form ?? {});
    else if (path === '/api/decide') {
      result = app.decide(user, String(body.approval), body.decision === 'rejected' ? 'rejected' : 'approved');
    } else if (path === '/api/retry') result = app.retry(user, String(body.request));
    else return null;
    return { ...app.view(user), result };
  }

  return createServer(async (req, res) => {
    const send = (status, type, body) => {
      res.writeHead(status, { 'content-type': `${type}; charset=utf-8`, 'cache-control': 'no-store' });
      res.end(body);
    };
    const json = (status, value) => send(status, 'application/json', JSON.stringify(value));
    try {
      const { pathname } = new URL(req.url, 'http://local');
      if (req.method === 'GET') {
        if (pathname === '/health') return json(200, { status: 'ok' });
        if (pathname === '/api/meta') return json(200, { users: USERS, systems: SYSTEMS, scripts: SCRIPTS, defaultEnd: isoIn(30) });
        if (!FILES[pathname]) return json(404, { error: 'Not found' });
        const [file, type] = FILES[pathname];
        return send(200, type, await readFile(new URL(`../public/${file}`, import.meta.url)));
      }
      let raw = '';
      for await (const chunk of req) {
        raw += chunk;
        if (raw.length > 30000) return json(413, { error: 'Request too large' });
      }
      const result = api(pathname, JSON.parse(raw || '{}'));
      return result ? json(200, result) : json(404, { error: 'Not found' });
    } catch {
      return json(422, { error: 'The request could not be read.' });
    }
  });
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  createApp().listen(Number(process.env.PORT ?? 8080), '0.0.0.0');
}
