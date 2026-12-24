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
app.use('*', serveStatic({ root: fileURLToPath(new URL('../../dist', import.meta.url)) }))

const server = serve({ fetch: app.fetch, port: Number(process.env.PORT ?? 8080), hostname: '0.0.0.0' }, (at) => console.log(`listening on ${at.port}`))
for (const signal of ['SIGTERM', 'SIGINT'] as const) {
  process.on(signal, () => server.close(() => void close().then(() => process.exit(0))))
}
