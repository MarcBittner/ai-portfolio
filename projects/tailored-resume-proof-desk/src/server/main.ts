import { fileURLToPath } from 'node:url'
import { serve } from '@hono/node-server'
import { serveStatic } from '@hono/node-server/serve-static'
import { createApp } from './app.ts'
import { connect } from './db.ts'
import { gateway } from './model.ts'

const url = process.env.DATABASE_URL
if (!url) throw new Error('Set DATABASE_URL to a PostgreSQL database.')
const { db, close } = await connect(url)
const app = createApp(db, process.env.LLM_GATEWAY_URL ? gateway(process.env.LLM_GATEWAY_URL) : null)

app.use('/assets/*', async (c, next) => {
  await next()
  if (c.res.ok) c.header('cache-control', 'public, max-age=31536000, immutable')
})
// The page names its scripts by hash, so an old copy of it would ask for files that are gone.
app.use('*', async (c, next) => {
  await next()
  if (c.res.headers.get('content-type')?.startsWith('text/html')) c.header('cache-control', 'no-cache')
})
app.use('*', serveStatic({ root: fileURLToPath(new URL('../../dist', import.meta.url)) }))

// A mistyped address leads to the app.
app.get('*', (c) => (c.req.path.startsWith('/assets/') ? c.notFound() : c.redirect('/', 302)))

const server = serve({ fetch: app.fetch, port: Number(process.env.PORT ?? 8080), hostname: '0.0.0.0' }, (at) => console.log(`listening on ${at.port}`))
for (const signal of ['SIGTERM', 'SIGINT'] as const) {
  process.on(signal, () => server.close(() => void close().then(() => process.exit(0))))
}
