import express, { type Request, type Response, type NextFunction } from 'express'
import { fileURLToPath } from 'node:url'
import { audit } from './audit.js'
import type { Cache } from './cache.js'
import { resetSchema, type Db } from './db.js'
import { Indexer } from './indexer.js'
import { CONFIRMATIONS, Market } from './market.js'

class Refused extends Error {
  constructor(message: string, readonly status = 409) { super(message) }
}

const LAG_ALERT = 5
const SORTS = { price_asc: 'l.price ASC', price_desc: 'l.price DESC', newest: 'l.listing_id DESC' } as const
const number = (v: unknown, fallback: number) => (Number.isFinite(Number(v)) && v !== '' && v != null ? Number(v) : fallback)

export async function createApp(db: Db, cache: Cache) {
  const market = new Market()
  const chainView = { head: () => market.chain.head(), block: (n: number) => market.chain.block(n) }
  const indexer = new Indexer(db, chainView, () => cache.bump())

  // One writer at a time: visitor actions and the block timer must not interleave.
  let queue: Promise<unknown> = Promise.resolve()
  const serial = <T>(work: () => Promise<T>): Promise<T> => {
    const next = queue.then(work, work)
    queue = next.catch(() => {})
    return next
  }

  const start = async () => {
    await resetSchema(db)
    indexer.reset()
    await market.seed(db)
    await cache.bump()
    await indexer.sync()
  }
  await serial(start)

  const orders = async () => {
    const { rows } = await db.query(`
      SELECT o.order_id, o.item, o.amount_due::text, o.shipped, coalesce(sum(p.amount),0)::text AS paid, max(p.block_number) AS paid_block
      FROM orders o LEFT JOIN payments p USING (order_id) GROUP BY o.order_id ORDER BY o.order_id DESC LIMIT 6`)
    return rows.map(r => {
      const confirmations = r.paid_block == null ? 0 : Math.max(0, indexer.indexed - r.paid_block + 1)
      const status = r.shipped ? 'shipped'
        : r.paid_block == null ? 'awaiting payment'
        : BigInt(r.paid) < BigInt(r.amount_due) ? 'underpaid'
        : confirmations < CONFIRMATIONS ? 'confirming' : 'ready to ship'
      return { id: r.order_id as number, item: r.item as string, amountDue: r.amount_due as string, paid: r.paid as string, confirmations: Math.min(confirmations, CONFIRMATIONS), status }
    })
  }
  const order = async (id: number) => {
    const found = (await orders()).find(o => o.id === id)
    if (!found) throw new Refused('No such order.', 404)
    return found
  }

  const status = () => {
    const lag = market.chain.head() - indexer.indexed
    return {
      head: market.chain.head(), indexed: indexer.indexed, lag, paused: indexer.paused,
      alert: lag > LAG_ALERT ? `Indexer is ${lag} blocks behind the chain (limit ${LAG_ALERT}).` : null,
      reorgs: indexer.reorgs, blocksRolledBack: indexer.rolledBack, duplicatesIgnored: indexer.duplicates,
      confirmationsNeeded: CONFIRMATIONS, cache: { hits: cache.hits, misses: cache.misses },
    }
  }

  const app = express()
  app.use(express.json({ limit: '4kb' }))
  app.use(express.static(fileURLToPath(new URL('../web', import.meta.url))))

  let lastSeen = Date.now()
  app.use('/api', (_req, _res, next) => { lastSeen = Date.now(); next() })

  app.get('/health', async (_req, res) => {
    await db.query('SELECT 1')
    const s = status()
    res.json({ status: s.alert ? 'degraded' : 'ok', head: s.head, indexed: s.indexed, lag: s.lag })
  })
  app.get('/api/status', (_req, res) => { res.json({ ...status(), notes: indexer.notes }) })

  app.get('/api/listings', async (req, res) => {
    const q = req.query
    const sort = SORTS[q.sort as keyof typeof SORTS] ?? SORTS.price_asc
    const filters = [
      typeof q.search === 'string' ? q.search.slice(0, 60) : '',
      typeof q.collection === 'string' ? q.collection.slice(0, 40) : '',
      number(q.maxPrice, 1e6),
      Math.min(Math.max(number(q.limit, 20), 1), 50),
      Math.max(number(q.offset, 0), 0),
    ] as const
    const t = performance.now()
    const out = await cache.through(JSON.stringify([sort, ...filters]), async () => (await db.query(`
      SELECT l.listing_id, l.token_id, t.name, t.collection, t.rarity, t.uri, l.seller, l.price::text AS price,
             (SELECT max(amount)::text FROM bids b WHERE b.listing_id = l.listing_id) AS top_bid
      FROM listings l JOIN tokens t USING (token_id)
      WHERE l.status = 'active' AND ($1 = '' OR strpos(lower(t.name), lower($1)) > 0) AND ($2 = '' OR t.collection = $2)
        AND l.price <= $3::numeric * 1e18
      ORDER BY ${sort} LIMIT $4 OFFSET $5`, [...filters])).rows)
    res.set('X-Cache', out.cache).json({ items: out.value, cache: out.cache, ms: Math.round((performance.now() - t) * 10) / 10 })
  })

  app.get('/api/nfts/:id', async (req, res) => {
    const id = Math.trunc(number(req.params.id, 0))
    const token = (await db.query(`
      SELECT t.*, o.owner, (s.token_id IS NOT NULL) AS staked FROM tokens t
      LEFT JOIN owners o USING (token_id) LEFT JOIN stakes s USING (token_id) WHERE t.token_id = $1`, [id])).rows[0]
    if (!token) throw new Refused('No such NFT.', 404)
    const history = (await db.query('SELECT block_number, name, args, tx_hash FROM events WHERE key = $1 ORDER BY block_number DESC, log_index DESC LIMIT 20', [`token:${id}`])).rows
    res.json({ ...token, history })
  })

  app.get('/api/orders', async (_req, res) => { res.json(await orders()) })

  app.post('/api/orders/:id/pay', async (req, res) => {
    res.json(await serial(async () => {
      const o = await order(Number(req.params.id))
      if (o.status !== 'awaiting payment') throw new Refused(`Order ${o.id} is already ${o.status}.`)
      if (indexer.paused) throw new Refused('Resume the indexer first.')
      market.pay(o.id, BigInt(o.amountDue))
      await indexer.sync()
      return order(o.id)
    }))
  })

  app.post('/api/orders/:id/ship', async (req, res) => {
    res.json(await serial(async () => {
      await indexer.sync()
      const o = await order(Number(req.params.id))
      if (indexer.paused) throw new Refused('Not shipped: the indexer is paused, so the payment cannot be checked against the chain.')
      if (o.status === 'confirming') throw new Refused(`Not shipped: the payment has ${o.confirmations} of ${CONFIRMATIONS} confirmations and could still be reorganised away.`)
      if (o.status !== 'ready to ship') throw new Refused(`Not shipped: order ${o.id} is ${o.status}.`)
      await db.query('UPDATE orders SET shipped = true WHERE order_id = $1', [o.id])
      return order(o.id)
    }))
  })

  app.post('/api/orders', async (_req, res) => {
    await serial(async () => {
      await db.query("INSERT INTO orders (item, amount_due) VALUES ('Founders hoodie', 120000000000000000)")
    })
    res.status(201).json(await orders())
  })

  app.post('/api/listings/:id/buy', async (req, res) => {
    res.json(await serial(async () => {
      if (indexer.paused) throw new Refused('Resume the indexer first.')
      await indexer.sync()
      const l = (await db.query("SELECT listing_id, token_id, seller, price::text FROM listings WHERE listing_id = $1 AND status = 'active'", [Math.trunc(number(req.params.id, 0))])).rows[0]
      if (!l) throw new Refused('That listing is no longer active.')
      market.buy(l.listing_id, l.seller, l.token_id, l.price)
      await indexer.sync()
      return { bought: l.token_id }
    }))
  })

  app.post('/api/chain/reorg', async (_req, res) => {
    res.json(await serial(async () => {
      // Deep enough to take every unconfirmed visitor payment or purchase, never a confirmed one.
      let depth = 3
      for (let back = 0; back < CONFIRMATIONS - 1; back++) {
        const block = market.chain.block(market.chain.head() - back)
        if (block?.txs.some(t => t.visitor)) depth = Math.max(depth, back + 1)
      }
      const { dropped } = market.reorg(depth)
      await indexer.sync()
      return { depth, droppedTransactions: dropped.length }
    }))
  })

  app.post('/api/chain/mine', async (_req, res) => {
    res.json(await serial(async () => {
      for (let i = 0; i < CONFIRMATIONS; i++) market.heartbeat()
      await indexer.sync()
      return status()
    }))
  })

  app.post('/api/indexer/redeliver', async (_req, res) => {
    res.json(await serial(async () => {
      let ignored = 0
      let delivered = 0
      for (let n = Math.max(0, indexer.indexed - 49); n <= indexer.indexed; n++) {
        const block = market.chain.block(n)
        if (!block || block.hash !== (await db.query('SELECT hash FROM blocks WHERE number = $1', [n])).rows[0]?.hash) continue
        delivered += block.logs.length
        ignored += await indexer.ingest(block)
      }
      indexer.note(`Redelivered ${delivered} events the indexer already had. ${ignored} ignored, ${delivered - ignored} applied.`)
      return { delivered, ignored }
    }))
  })

  app.post('/api/indexer/pause', async (_req, res) => {
    res.json(await serial(async () => {
      indexer.paused = true
      for (let i = 0; i < 8; i++) market.heartbeat()
      indexer.note('Indexer paused. The chain keeps producing blocks.')
      return status()
    }))
  })
  app.post('/api/indexer/resume', async (_req, res) => {
    res.json(await serial(async () => {
      indexer.paused = false
      await indexer.sync()
      return status()
    }))
  })

  app.get('/api/audit', async (_req, res) => {
    res.json(await serial(() => audit(db, chainView, indexer.indexed)))
  })
  app.post('/api/reset', async (_req, res) => {
    await serial(start)
    res.json(status())
  })

  app.use((err: Error, _req: Request, res: Response, _next: NextFunction) => {
    const code = err instanceof Refused ? err.status : 500
    if (code === 500) console.error(err)
    res.status(code).json({ error: code === 500 ? 'Something went wrong on the server.' : err.message })
  })

  const tick = () => serial(async () => {
    // Stop producing blocks when nobody is watching, and start over before the chain grows large.
    if (Date.now() - lastSeen > 5 * 60_000) return
    if (market.chain.head() > 3000) return start()
    market.heartbeat()
    await indexer.sync()
  })

  return { app, indexer, market, tick }
}
