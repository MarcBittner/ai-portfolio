import { fileURLToPath } from 'node:url'
import { createApp } from './app.js'
import { connect, startAnvil } from './chain.js'
import { openDb } from './db.js'
import { Indexer } from './indexer.js'
import { Monitor } from './monitor.js'
import { seed } from './sample.js'

const anvil = await startAnvil(Number(process.env.ANVIL_PORT ?? 8545))
anvil.proc.on('exit', () => process.exit(1))
for (const s of ['SIGTERM', 'SIGINT'] as const) process.on(s, () => (anvil.proc.removeAllListeners('exit').kill(), process.exit(0)))

const chain = connect(anvil.url)
const db = await openDb(process.env.DATABASE_URL!)
const pool = await chain.deploy()
const indexer = new Indexer(db, chain, pool, await chain.read.getBlockNumber())
const monitor = new Monitor(indexer)
await seed(db, chain, pool)
await indexer.tick()
setInterval(() => void indexer.tick().then(() => monitor.check()), 700)

const webDir = fileURLToPath(new URL('../../web', import.meta.url))
const port = Number(process.env.PORT ?? 8080)
createApp({ db, chain, pool, indexer, monitor, webDir }).listen(port, '0.0.0.0', () => console.log(`listening on ${port}, pool ${pool}`))
