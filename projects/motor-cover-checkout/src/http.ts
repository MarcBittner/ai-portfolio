import { randomUUID } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { createServer, type IncomingMessage, type Server, type ServerResponse } from 'node:http';
import { join } from 'node:path';
import type { Checkout } from './checkout';
import { quotes, Refused } from './domain';

const FILES: Record<string, [string, string]> = {
  '/': ['index.html', 'text/html; charset=utf-8'],
  '/main.js': ['main.js', 'text/javascript; charset=utf-8'],
  '/main.css': ['main.css', 'text/css; charset=utf-8'],
};

function send(res: ServerResponse, status: number, body: string | Buffer, type = 'application/json'): void {
  res.writeHead(status, {
    'content-type': type,
    'content-security-policy': "default-src 'self'",
    'x-content-type-options': 'nosniff',
    'cache-control': 'no-store',
  });
  res.end(body);
}

async function readBody(req: IncomingMessage): Promise<string> {
  let body = '';
  for await (const chunk of req) {
    body += chunk;
    if (body.length > 10_000) throw new Refused(413, 'Request too large.');
  }
  return body;
}

function parse(body: string): Record<string, unknown> {
  try {
    const v = JSON.parse(body || '{}');
    if (v && typeof v === 'object') return v;
  } catch {
    // falls through to the refusal
  }
  throw new Refused(400, 'Body must be a JSON object.');
}

export function server(checkout: Checkout, publicDir: string): Server {
  return createServer(async (req, res) => {
    const requestId = randomUUID().slice(0, 8);
    const url = new URL(req.url ?? '/', 'http://local');
    const path = url.pathname;
    res.setHeader('x-request-id', requestId);
    try {
      if (req.method === 'GET') {
        if (path === '/health') return send(res, 200, '{"ok":true}');
        if (path === '/api/board') return send(res, 200, JSON.stringify(await checkout.board()));
        if (path === '/api/quotes') {
          const list = quotes(Number(url.searchParams.get('carValue')), Number(url.searchParams.get('claimFreeYears')));
          return send(res, 200, JSON.stringify(list));
        }
        if (path === '/metrics') {
          const { checks } = await checkout.board();
          const lines = checks.map((c) => `checkout_invariant_broken{check="${c.name}"} ${c.broken}`);
          return send(res, 200, `${lines.join('\n')}\n`, 'text/plain; charset=utf-8');
        }
        const file = FILES[path];
        if (file) return send(res, 200, await readFile(join(publicDir, file[0])), file[1]);
      }
      if (req.method === 'POST') {
        // A JSON content type cannot be sent cross-site without a preflight.
        if (!req.headers['content-type']?.startsWith('application/json')) throw new Refused(415, 'Send JSON.');
        const raw = await readBody(req);
        if (path === '/webhooks/payment') {
          await checkout.webhook({ body: raw, signature: String(req.headers['x-signature'] ?? '') }, requestId);
          return send(res, 200, '{"ok":true}');
        }
        const input = parse(raw);
        if (path === '/api/orders') return send(res, 201, JSON.stringify({ id: await checkout.createOrder(input, requestId) }));
        const step = /^\/api\/orders\/([a-z0-9-]+)\/(identity|approve|pay)$/.exec(path);
        if (step) {
          const [, id, action] = step;
          if (action === 'identity') await checkout.checkIdentity(id, input.idNumber, requestId);
          else if (action === 'approve') await checkout.approveIdentity(id, requestId);
          else await checkout.pay(id, input.fault, requestId);
          return send(res, 200, '{"ok":true}');
        }
        if (path === '/api/recover') return send(res, 200, JSON.stringify({ looked: await checkout.recover(requestId) }));
        if (path === '/api/reset') {
          await checkout.reset();
          return send(res, 200, '{"ok":true}');
        }
      }
      send(res, 404, '{"error":"Not found."}');
    } catch (e) {
      if (e instanceof Refused) return send(res, e.code, JSON.stringify({ error: e.message }));
      console.error(JSON.stringify({ level: 'error', requestId, msg: e instanceof Error ? e.message : String(e) }));
      send(res, 500, JSON.stringify({ error: `Something failed. Reference ${requestId}.` }));
    }
  });
}
