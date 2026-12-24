import { createApp } from './app.js'
import { openCache } from './cache.js'
import { openDb } from './db.js'

const db = await openDb(process.env.DATABASE_URL!)
const cache = await openCache(process.env.REDIS_URL ?? 'redis://127.0.0.1:6379')
const { app, tick } = await createApp(db, cache)
setInterval(() => tick().catch(e => console.error('tick', e)), 5000)
app.listen(Number(process.env.PORT ?? 8080), '0.0.0.0', () => console.log('listening'))
