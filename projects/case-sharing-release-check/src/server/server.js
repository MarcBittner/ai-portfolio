import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { loadWorkspace } from '../engine/org.js';
import { MetadataError } from '../engine/metadata.js';

const root = new URL('../../', import.meta.url);
const STATIC = {
  '/': ['public/index.html', 'text/html; charset=utf-8'],
  '/styles.css': ['public/styles.css', 'text/css'],
  '/app.js': ['dist/app.js', 'text/javascript']
};

function send(res, status, body, type = 'application/json') {
  res.writeHead(status, { 'content-type': type, 'x-content-type-options': 'nosniff', 'cache-control': 'no-store' });
  res.end(type === 'application/json' ? JSON.stringify(body) : body);
}

async function readJson(req) {
  let size = 0;
  const chunks = [];
  for await (const chunk of req) {
    size += chunk.length;
    if (size > 100_000) throw new MetadataError('request is larger than 100 KB');
    chunks.push(chunk);
  }
  try {
    return JSON.parse(Buffer.concat(chunks).toString() || '{}') || {};
  } catch {
    throw new MetadataError('request body is not JSON');
  }
}

export function makeServer(workspace = loadWorkspace(fileURLToPath(new URL('org', root)))) {
  return createServer(async (req, res) => {
    try {
      const url = new URL(req.url, 'http://localhost');
      if (req.method === 'GET' && url.pathname === '/health') return send(res, 200, { ok: true });
      if (req.method === 'GET' && url.pathname === '/api/org') return send(res, 200, workspace.summary());
      if (req.method === 'GET' && url.pathname === '/api/access') {
        const result = workspace.access(url.searchParams.get('user'), url.searchParams.get('case'));
        return result ? send(res, 200, result) : send(res, 404, { error: 'unknown user or case' });
      }
      if (req.method === 'POST' && url.pathname === '/api/check') {
        const body = await readJson(req);
        const result = workspace.check(body.changeId, body.files);
        return result ? send(res, 200, result) : send(res, 404, { error: 'unknown change' });
      }
      const entry = req.method === 'GET' && Object.hasOwn(STATIC, url.pathname) && STATIC[url.pathname];
      if (entry) return send(res, 200, await readFile(new URL(entry[0], root)), entry[1]);
      return send(res, 404, { error: 'not found' });
    } catch (error) {
      if (error instanceof MetadataError) return send(res, 422, { error: error.message });
      console.error(error);
      return send(res, 500, { error: 'the check failed' });
    }
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const port = Number(process.env.PORT || 8080);
  makeServer().listen(port, '0.0.0.0', () => console.log(`listening on ${port}`));
}
