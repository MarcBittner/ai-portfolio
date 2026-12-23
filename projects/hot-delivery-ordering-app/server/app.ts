import { createReadStream, existsSync, statSync } from 'node:fs'
import { createServer, type IncomingMessage, type ServerResponse } from 'node:http'
import { extname, join, normalize, sep } from 'node:path'
import { Refused, Store } from './store.ts'

const types: Record<string, string> = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json',
  '.ico': 'image/x-icon',
  '.png': 'image/png',
}

function send(res: ServerResponse, status: number, body: unknown) {
  res.writeHead(status, { 'content-type': 'application/json', 'cache-control': 'no-store' })
  res.end(JSON.stringify(body))
}

async function body(req: IncomingMessage): Promise<Record<string, any>> {
  let raw = ''
  for await (const chunk of req) {
    raw += chunk
    if (raw.length > 10_000) throw new Refused(413, 'Request is too large')
  }
  try {
    const parsed = JSON.parse(raw || '{}')
    if (parsed && typeof parsed === 'object') return parsed
  } catch {}
  throw new Refused(400, 'Body must be a JSON object')
}

export function app(dist: string, store = new Store()) {
  return createServer(async (req, res) => {
    const path = (req.url ?? '/').split('?')[0]
    try {
      if (path === '/health') return send(res, 200, { ok: true })
      if (path === '/api/orders' && req.method === 'GET') return send(res, 200, { orders: store.orders })
      if (path === '/api/orders' && req.method === 'POST') {
        const key = String(req.headers['idempotency-key'] ?? '')
        if (!key || key.length > 80) throw new Refused(400, 'Idempotency-Key header is required')
        const { dropReply, ...draft } = await body(req)
        const placed = store.place(key, draft as any)
        // 424, not 502/504: a proxy would swap a gateway error for its own page.
        if (dropReply && !placed.replayed) throw new Refused(424, 'The reply was lost on the way back')
        return send(res, placed.replayed ? 200 : 201, placed)
      }
      const action = path.match(/^\/api\/orders\/([\w-]+)\/(advance|pickup)$/)
      if (action && req.method === 'POST') {
        const [, id, verb] = action
        const order = verb === 'advance' ? store.advance(id) : store.pickup(id, String((await body(req)).slot))
        return send(res, 200, { order })
      }
      if (path === '/api/reset' && req.method === 'POST') {
        store.reset()
        return send(res, 200, { orders: store.orders })
      }
      if (path.startsWith('/api/')) throw new Refused(404, 'Not found')

      let file = join(dist, normalize(path))
      if (!file.startsWith(dist + sep) || !existsSync(file) || !statSync(file).isFile()) file = join(dist, 'index.html')
      if (!existsSync(file)) throw new Refused(404, 'Web build is missing. Run npm run build.')
      res.writeHead(200, { 'content-type': types[extname(file)] ?? 'application/octet-stream' })
      createReadStream(file).pipe(res)
    } catch (e) {
      if (e instanceof Refused) return send(res, e.status, { error: e.message })
      console.error(e)
      send(res, 500, { error: 'Something went wrong' })
    }
  })
}
