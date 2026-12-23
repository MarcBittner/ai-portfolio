import { createReadStream, existsSync, statSync } from 'node:fs'
import { createServer } from 'node:http'
import { extname, join, normalize } from 'node:path'
import { artwork, page } from './catalog.js'

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png' }

function send(res, status, type, body, cache = 'no-store') {
  res.writeHead(status, { 'content-type': type, 'content-length': Buffer.byteLength(body), 'cache-control': cache })
  res.end(body)
}

const json = (res, status, data) => send(res, status, 'application/json', JSON.stringify(data))

export function createApp(dist) {
  return createServer((req, res) => {
    const url = new URL(req.url, 'http://local')
    const q = url.searchParams
    if (req.method !== 'GET' && req.method !== 'HEAD') return json(res, 405, { error: 'read only' })
    if (url.pathname === '/health') return json(res, 200, { ok: true })
    if (url.pathname === '/api/rows') {
      return json(res, 200, page(Number(q.get('offset')), Number(q.get('limit')), q.get('continue') === '1'))
    }
    const art = url.pathname.match(/^\/api\/art\/(\d{1,5})\.svg$/)
    if (art) {
      return send(res, 200, 'image/svg+xml', artwork(Number(art[1]), { fit: q.get('fit') === '1', sharp: q.get('sharp') === '1' }))
    }
    if (url.pathname.startsWith('/api/')) return json(res, 404, { error: 'not found' })
    let file = join(dist, normalize(url.pathname))
    if (!file.startsWith(dist) || !existsSync(file) || !statSync(file).isFile()) file = join(dist, 'index.html')
    if (!existsSync(file)) return json(res, 404, { error: 'front end not built' })
    res.writeHead(200, {
      'content-type': TYPES[extname(file)] ?? 'application/octet-stream',
      // Stops a proxy injecting scripts into the page being measured.
      'cache-control': 'no-cache, no-transform',
    })
    createReadStream(file).pipe(res)
  })
}
