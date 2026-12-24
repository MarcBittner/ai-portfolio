import { createServer, type IncomingMessage, type ServerResponse } from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, join, normalize } from 'node:path';
import { acceptance, parseSolution, promote, reply, review } from './core/engine.ts';
import { write } from './model.ts';

const DIST = join(import.meta.dirname, '..', 'dist');
const TYPES: Record<string, string> = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css' };

function send(res: ServerResponse, status: number, body: unknown) {
  res.writeHead(status, { 'content-type': 'application/json', 'cache-control': 'private, no-store' });
  res.end(JSON.stringify(body));
}

async function read(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = '';
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 8000) throw new Error('petición demasiado grande');
  }
  return JSON.parse(raw || '{}') ?? {};
}

export const server = createServer(async (req, res) => {
  const path = new URL(req.url ?? '/', 'http://x').pathname;
  if (path === '/health') return send(res, 200, { status: 'ok', model: Boolean(process.env.LLM_GATEWAY_URL) });
  if (req.method === 'POST' && path.startsWith('/api/')) {
    try {
      const body = await read(req);
      const solution = parseSolution(body.solution);
      if (path === '/api/review') return send(res, 200, { findings: review(solution) });
      if (path === '/api/tests') return send(res, 200, { results: acceptance(solution) });
      if (path === '/api/promote') return send(res, 200, promote(solution, Number(body.from), String(body.approver)));
      if (path === '/api/ask') {
        const question = String(body.question ?? '').slice(0, 300);
        const answer = reply(solution, question);
        if (!answer.source) return send(res, 200, { ...answer, origin: 'Sin modelo: respuesta fija del agente.' });
        const visitor = String(req.headers['x-forwarded-for'] ?? req.socket.remoteAddress ?? '').split(',')[0].trim();
        return send(res, 200, { ...answer, ...(await write(question, answer.source, visitor)) });
      }
      return send(res, 404, { error: 'no existe' });
    } catch (e) {
      return send(res, 400, { error: e instanceof Error ? e.message : 'petición no válida' });
    }
  }
  const file = normalize(path === '/' ? '/index.html' : path);
  try {
    const data = await readFile(join(DIST, file));
    res.writeHead(200, { 'content-type': TYPES[extname(file)] ?? 'application/octet-stream' });
    res.end(data);
  } catch {
    send(res, 404, { error: 'no existe' });
  }
});

server.listen(Number(process.env.PORT ?? 8080));
