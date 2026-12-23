import { readFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import { extname, join, normalize } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createApp } from './app'

const web = join(fileURLToPath(new URL('.', import.meta.url)), 'web')
const types: Record<string, string> = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css' }
const handle = createApp()

createServer(async (req, res) => {
  const path = new URL(req.url ?? '/', 'http://x').pathname
  const json = (status: number, body: unknown) => res.writeHead(status, { 'content-type': 'application/json' }).end(JSON.stringify(body))

  if (path === '/health' || path.startsWith('/api/')) {
    let raw = ''
    for await (const chunk of req) {
      raw += chunk
      if (raw.length > 10_000) return json(413, { error: 'Request too large' })
    }
    let body: unknown
    try {
      body = raw ? JSON.parse(raw) : {}
    } catch {
      return json(400, { error: 'Body is not JSON' })
    }
    const reply = handle(req.method ?? 'GET', path, body)
    return json(reply.status, reply.body)
  }

  const file = join(web, normalize(path === '/' ? '/index.html' : path))
  try {
    const data = await readFile(file)
    res.writeHead(200, { 'content-type': types[extname(file)] ?? 'application/octet-stream' }).end(data)
  } catch {
    json(404, { error: 'Not found' })
  }
}).listen(Number(process.env.PORT ?? 8080))
