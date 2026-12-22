import { readFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { Refused, createDesk } from './desk.ts';

let desk = await createDesk();
const STATIC: Record<string, [string, string]> = {
  '/': ['index.html', 'text/html; charset=utf-8'],
  '/app.js': ['app.js', 'text/javascript'],
  '/app.css': ['app.css', 'text/css'],
};

createServer(async (req, res) => {
  const send = (code: number, body: unknown) => {
    res.writeHead(code, { 'content-type': 'application/json' });
    res.end(JSON.stringify(body));
  };
  try {
    const path = (req.url ?? '/').split('?')[0];
    if (path === '/health') return send(200, { ok: true });
    if (req.method === 'GET' && STATIC[path]) {
      const [file, type] = STATIC[path];
      res.writeHead(200, { 'content-type': type });
      return void res.end(await readFile(new URL(`../public/${file}`, import.meta.url)));
    }
    if (req.method === 'GET' && path === '/api/state') return send(200, desk.state());
    if (req.method === 'GET' && path === '/api/cloudformation') return send(200, desk.cfn());
    if (req.method !== 'POST') return send(404, { error: 'not found' });

    let raw = '';
    for await (const chunk of req) {
      raw += chunk;
      if (raw.length > 4000) return send(413, { error: 'request too large' });
    }
    const body = raw ? JSON.parse(raw) : {};
    switch (path) {
      case '/api/rewire': desk.rewire(body.block, body.branch, body.target); break;
      case '/api/test': return send(200, { results: await desk.test() });
      case '/api/publish': await desk.publish(); break;
      case '/api/rollback': desk.rollback(); break;
      case '/api/call': return send(200, { call: await desk.call(body), state: desk.state() });
      case '/api/wrap': desk.wrap(body.contactId, body.disposition); break;
      case '/api/reset': desk = await createDesk(); break;
      default: return send(404, { error: 'not found' });
    }
    send(200, desk.state());
  } catch (err) {
    send(err instanceof Refused ? 409 : 400, { error: (err as Error).message });
  }
}).listen(Number(process.env.PORT ?? 8080));
