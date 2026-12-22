import { createReadStream, statSync } from 'node:fs';
import { createServer, type IncomingMessage, type ServerResponse } from 'node:http';
import { extname, join, normalize } from 'node:path';
import { dryRun, importFile, importRun } from './migrate/run.js';
import { emptyDecisions, type Decisions } from './shared/types.js';

const MIME: Record<string, string> = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css' };

const send = (res: ServerResponse, status: number, body: unknown) => {
  res.writeHead(status, { 'content-type': 'application/json' });
  res.end(JSON.stringify(body));
};

async function readBody(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = '';
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 100_000) throw new Error('body too large');
  }
  const parsed: unknown = JSON.parse(raw || '{}');
  if (!parsed || typeof parsed !== 'object') throw new Error('expected an object');
  return parsed as Record<string, unknown>;
}

const strings = (value: unknown): Record<string, string> =>
  Object.fromEntries(
    Object.entries((value ?? {}) as Record<string, unknown>).filter(([, v]) => typeof v === 'string'),
  ) as Record<string, string>;

function parseDecisions(value: unknown): Decisions {
  const d = { ...emptyDecisions(), ...((value ?? {}) as Partial<Decisions>) };
  return {
    types: strings(d.types) as Decisions['types'],
    redirects: strings(d.redirects),
    alt: strings(d.alt),
    fallback: Object.fromEntries(Object.entries(d.fallback ?? {}).map(([k, v]) => [k, v === true])),
  };
}

export const app = (root = 'public') =>
  createServer(async (req, res) => {
    const path = new URL(req.url ?? '/', 'http://x').pathname;
    if (path === '/health') return send(res, 200, { ok: true });
    if (req.method === 'POST') {
      try {
        const body = await readBody(req);
        const result = dryRun(parseDecisions(body.decisions));
        if (path === '/api/dry-run') return send(res, 200, result);
        const failing = result.checks.filter((c) => !c.passed).map((c) => c.title);
        if (failing.length) return send(res, 409, { error: `Blocked by: ${failing.join(', ')}` });
        if (path === '/api/import') return send(res, 200, importRun(result, strings(body.environment)));
        if (path === '/api/export') return send(res, 200, importFile(result));
        return send(res, 404, { error: 'not found' });
      } catch (e) {
        return send(res, 400, { error: (e as Error).message });
      }
    }
    let file = join(root, normalize(path));
    try {
      if (statSync(file).isDirectory()) file = join(file, 'index.html');
      statSync(file);
    } catch {
      return send(res, 404, { error: 'not found' });
    }
    res.writeHead(200, { 'content-type': MIME[extname(file)] ?? 'application/octet-stream' });
    createReadStream(file).pipe(res);
  });
