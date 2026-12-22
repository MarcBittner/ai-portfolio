import { randomBytes } from 'node:crypto'
import { existsSync } from 'node:fs'
import express, { type NextFunction, type Request, type Response } from 'express'
import { isAddress, parseTransaction, verifyMessage, type Address, type Hex, type TransactionSerialized } from 'viem'
import { CHAIN_ID, KINDS, STEPS, points, signInMessage, stepsDone, type Kind, type Totals } from '../shared/campaign.js'
import type { Chain } from './chain.js'
import type { Db } from './db.js'
import type { Indexer } from './indexer.js'
import type { Monitor } from './monitor.js'
import { burst } from './sample.js'

const READS = new Set([
  'eth_chainId', 'eth_blockNumber', 'eth_call', 'eth_estimateGas', 'eth_gasPrice', 'eth_maxPriorityFeePerGas', 'eth_feeHistory',
  'eth_getBalance', 'eth_getBlockByNumber', 'eth_getTransactionCount', 'eth_getTransactionByHash', 'eth_getTransactionReceipt',
])

/** The browser reaches the node only through this: reads, plus signed calls to the campaign contract. */
export function rpcAllowed(pool: Address, method: unknown, params: unknown): boolean {
  if (typeof method !== 'string') return false
  if (READS.has(method)) return true
  if (method !== 'eth_sendRawTransaction' || !Array.isArray(params)) return false
  try {
    const tx = parseTransaction(params[0] as TransactionSerialized)
    return tx.to?.toLowerCase() === pool.toLowerCase() && !tx.value && (tx.data?.length ?? 0) <= 138
  } catch {
    return false
  }
}

export type Deps = { db: Db; chain: Chain; pool: Address; indexer: Indexer; monitor: Monitor; webDir?: string; stallMs?: number }

export function createApp({ db, chain, pool, indexer, monitor, webDir, stallMs = 90_000 }: Deps) {
  const app = express()
  app.disable('x-powered-by')
  app.use(express.json({ limit: '32kb' }))

  const hits = new Map<string, number>()
  setInterval(() => hits.clear(), 60_000).unref()
  const limit = (max: number) => (req: Request, res: Response, next: NextFunction) => {
    const key = `${req.path}|${req.get('cf-connecting-ip') ?? req.ip}`
    const n = (hits.get(key) ?? 0) + 1
    hits.set(key, n)
    if (n > max) return void res.status(429).json({ error: 'Too many requests. Try again in a minute.' })
    next()
  }

  let bursts = 0
  let resume: NodeJS.Timeout | undefined

  app.get('/health', async (_req, res) => {
    await db.query('SELECT 1')
    res.json({ ok: true, head: Number(await chain.read.getBlockNumber()) })
  })

  app.get('/metrics', (_req, res) => void res.type('text/plain').send(monitor.metrics()))

  app.get('/api/config', (_req, res) => void res.json({ pool, chainId: CHAIN_ID }))

  app.post('/api/nonce', limit(30), async (req, res) => {
    const { address } = req.body ?? {}
    if (!isAddress(address)) return void res.status(400).json({ error: 'Not a wallet address' })
    const nonce = randomBytes(12).toString('hex')
    await db.query('INSERT INTO nonces (address, nonce) VALUES ($1,$2) ON CONFLICT (address) DO UPDATE SET nonce = $2', [address.toLowerCase(), nonce])
    res.json({ message: signInMessage(address, nonce) })
  })

  app.post('/api/signin', limit(30), async (req, res) => {
    const { address, signature } = req.body ?? {}
    if (!isAddress(address) || typeof signature !== 'string') return void res.status(400).json({ error: 'Address and signature required' })
    // The nonce is consumed whether or not the signature checks out.
    const { rows } = await db.query('DELETE FROM nonces WHERE address = $1 RETURNING nonce', [address.toLowerCase()])
    const ok = rows[0] && (await verifyMessage({ address, message: signInMessage(address, rows[0].nonce), signature: signature as Hex }).catch(() => false))
    if (!ok) return void res.status(401).json({ error: 'Signature does not match this wallet' })
    await db.query('INSERT INTO wallets (address, sample) VALUES ($1, false) ON CONFLICT DO NOTHING', [address.toLowerCase()])
    await chain.fund(address)
    res.json({ ok: true })
  })

  app.post('/rpc', limit(600), async (req, res) => {
    const { id, method, params } = req.body ?? {}
    if (!rpcAllowed(pool, method, params)) {
      return void res.json({ jsonrpc: '2.0', id: id ?? null, error: { code: -32601, message: 'Blocked by the RPC policy' } })
    }
    const upstream = await fetch(chain.url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ jsonrpc: '2.0', id, method, params }) })
    const body = await upstream.text()
    // Automine has already sealed the block, so index it before the browser reads the dashboard again.
    if (method === 'eth_sendRawTransaction') await indexer.tick()
    res.type('application/json').send(body)
  })

  app.get('/api/dashboard', async (req, res) => {
    const [wallets, rows] = await Promise.all([
      db.query<{ address: string; sample: boolean }>('SELECT address, sample FROM wallets'),
      db.query<{ wallet: string; kind: Kind; count: string; amount: string }>('SELECT wallet, kind, count(*) AS count, sum(amount) AS amount FROM events GROUP BY wallet, kind'),
    ])
    const totals = new Map<string, Totals>()
    for (const r of rows.rows) totals.set(r.wallet, { ...totals.get(r.wallet), [r.kind]: { count: Number(r.count), amount: Number(r.amount) } })
    const funnel = STEPS.map((s) => ({ ...s, wallets: 0 }))
    const board = wallets.rows.map((w) => {
      const t = totals.get(w.address) ?? {}
      stepsDone(t).every((done, i) => done && (funnel[i]!.wallets++, true))
      return { address: w.address, sample: w.sample, points: points(t), totals: t }
    })
    board.sort((a, b) => b.points - a.points || a.address.localeCompare(b.address))
    const volume = Object.fromEntries(KINDS.map((k) => [k, rows.rows.filter((r) => r.kind === k).reduce((s, r) => s + Number(r.amount), 0)]))
    const me = String(req.query.wallet ?? '').toLowerCase()
    const rank = board.findIndex((w) => w.address === me)
    res.json({
      wallets: board.length,
      funnel,
      volume,
      leaders: board.slice(0, 8).map(({ totals: _, ...w }) => w),
      me: rank < 0 ? null : { rank: rank + 1, points: board[rank]!.points, steps: stepsDone(board[rank]!.totals), totals: board[rank]!.totals },
      indexer: {
        head: Number(indexer.head),
        indexed: Number(indexer.indexed),
        paused: indexer.paused,
        reorgs: indexer.reorgs,
        rolledBack: indexer.rolledBack,
      },
      alerts: monitor.alerts,
    })
  })

  app.post('/api/ops/stall', limit(6), async (_req, res) => {
    indexer.paused = true
    clearTimeout(resume)
    resume = setTimeout(() => (indexer.paused = false), stallMs)
    await burst(db, chain, pool, 5 * bursts++)
    await indexer.tick()
    monitor.check()
    res.json({ ok: true })
  })

  app.post('/api/ops/resume', limit(30), async (_req, res) => {
    indexer.paused = false
    clearTimeout(resume)
    await indexer.tick()
    monitor.check()
    res.json({ ok: true })
  })

  app.post('/api/ops/reorg', limit(6), async (_req, res) => {
    const depth = 1
    await chain.test.request({ method: 'anvil_reorg' as never, params: [depth, []] as never })
    await indexer.tick()
    res.json({ ok: true, depth })
  })

  if (webDir && existsSync(webDir)) app.use(express.static(webDir))

  app.use((err: Error, _req: Request, res: Response, _next: NextFunction) => {
    console.error(err)
    res.status(500).json({ error: 'Server error' })
  })
  return app
}
