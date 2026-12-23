import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { review, MAX_SOURCE } from './lib/review.js';
import { samples } from './samples/index.js';

const pub = fileURLToPath(new URL('../public/', import.meta.url));
const files = {
  '/': ['index.html', 'text/html; charset=utf-8'],
  '/app.js': ['app.js', 'text/javascript; charset=utf-8'],
  '/app.css': ['app.css', 'text/css; charset=utf-8'],
};

function send(res, status, type, body) {
  res.writeHead(status, { 'content-type': type, 'x-content-type-options': 'nosniff', 'cache-control': 'no-cache' });
  res.end(body);
}
const json = (res, status, value) => send(res, status, 'application/json', JSON.stringify(value));

async function body(req) {
  let size = 0;
  const chunks = [];
  for await (const chunk of req) {
    size += chunk.length;
    if (size > MAX_SOURCE * 2) throw new RangeError('That file is too large to review here.');
    chunks.push(chunk);
  }
  return JSON.parse(Buffer.concat(chunks).toString('utf8'));
}

export const server = createServer(async (req, res) => {
  const path = req.url.split('?')[0];
  try {
    if (path === '/health') return json(res, 200, { ok: true });
    if (path === '/api/samples') return json(res, 200, samples());
    if (path === '/api/review' && req.method === 'POST') {
      const { source } = await body(req);
      if (typeof source !== 'string' || !source.trim()) return json(res, 400, { error: 'Paste an Apex class or trigger first.' });
      return json(res, 200, review(source));
    }
    if (files[path]) return send(res, 200, files[path][1], await readFile(pub + files[path][0]));
    json(res, 404, { error: 'Not found' });
  } catch (error) {
    const known = error instanceof RangeError || error instanceof SyntaxError;
    json(res, known ? 400 : 500, { error: known ? error.message : 'Something went wrong.' });
  }
});

if (process.argv[1] === fileURLToPath(import.meta.url)) server.listen(process.env.PORT || 8080);
