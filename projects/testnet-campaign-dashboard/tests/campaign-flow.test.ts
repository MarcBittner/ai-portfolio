import type { ChildProcess } from 'node:child_process'
import type { AddressInfo } from 'node:net'
import type { Server } from 'node:http'
import { parseEther, type Address } from 'viem'
import { generatePrivateKey, privateKeyToAccount } from 'viem/accounts'
import { foundry } from 'viem/chains'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { createApp, rpcAllowed } from '../src/server/app.js'
import { connect, startAnvil, type Chain } from '../src/server/chain.js'
import { openDb, type Db } from '../src/server/db.js'
import { Indexer } from '../src/server/indexer.js'
import { Monitor } from '../src/server/monitor.js'

let proc: ChildProcess, chain: Chain, db: Db, pool: Address, indexer: Indexer, monitor: Monitor, server: Server, base: string

beforeAll(async () => {
  const anvil = await startAnvil(18500 + Math.floor(Math.random() * 1000))
  proc = anvil.proc
  chain = connect(anvil.url)
  db = await openDb(process.env.DATABASE_URL!)
  pool = await chain.deploy()
  indexer = new Indexer(db, chain, pool, await chain.read.getBlockNumber())
  monitor = new Monitor(indexer)
  server = createApp({ db, chain, pool, indexer, monitor }).listen(0)
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`
})

afterAll(async () => {
  server?.close()
  await db?.end()
  proc?.kill()
})

const post = (path: string, body: unknown) => fetch(base + path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })
const events = async (wallet: string) => (await db.query('SELECT kind FROM events WHERE wallet = $1 ORDER BY block_number', [wallet.toLowerCase()])).rows.map((r) => r.kind)

async function user() {
  const a = privateKeyToAccount(generatePrivateKey())
  await chain.fund(a.address)
  return a
}

describe('indexer', () => {
  it('records each contract event once, however often it runs', async () => {
    const a = await user()
    await chain.send(a, pool, 'claim')
    await chain.send(a, pool, 'swap', [500n])
    await indexer.tick()
    await indexer.tick()
    expect(await events(a.address)).toEqual(['claim', 'swap'])
  })

  it('removes events that a reorg dropped from the chain', async () => {
    const a = await user()
    await chain.send(a, pool, 'claim')
    await chain.send(a, pool, 'swap', [500n])
    await indexer.tick()
    await post('/api/ops/reorg', {})
    expect(await events(a.address)).toEqual(['claim'])
    expect(indexer.reorgs).toBe(1)
    expect(indexer.indexed).toBe(await chain.read.getBlockNumber())
  })

  it('alerts while stalled and clears the alert after catching up', async () => {
    await post('/api/ops/stall', {})
    expect(monitor.alerts.find((x) => !x.resolvedAt)?.name).toBe('IndexerLag')
    expect(monitor.metrics()).toContain('indexer_lag_blocks 5')
    await post('/api/ops/resume', {})
    expect(monitor.alerts.filter((x) => !x.resolvedAt)).toEqual([])
  })
})

describe('contract', () => {
  it('refuses a borrow past 70% loan-to-value', async () => {
    const a = await user()
    await chain.send(a, pool, 'claim')
    await chain.send(a, pool, 'swap', [1000n])
    await chain.send(a, pool, 'supply', [1000n])
    await expect(chain.send(a, pool, 'borrow', [701n])).rejects.toThrow(/loan-to-value/)
    await chain.send(a, pool, 'borrow', [700n])
  })
})

describe('sign-in and RPC policy', () => {
  it('rejects a signature from another wallet and will not reuse the nonce', async () => {
    const [a, b] = [await user(), await user()]
    const { message } = (await (await post('/api/nonce', { address: a.address })).json()) as { message: string }
    expect((await post('/api/signin', { address: a.address, signature: await b.signMessage({ message }) })).status).toBe(401)
    expect((await post('/api/signin', { address: a.address, signature: await a.signMessage({ message }) })).status).toBe(401)
  })

  it('forwards only reads and calls to the campaign contract', async () => {
    const a = await user()
    const sign = (to: Address, value = 0n) => a.signTransaction({ chainId: foundry.id, to, value, gas: 100_000n, maxFeePerGas: parseEther('0.00000001'), maxPriorityFeePerGas: 1n, nonce: 0 })
    expect(rpcAllowed(pool, 'eth_blockNumber', [])).toBe(true)
    expect(rpcAllowed(pool, 'anvil_reorg', [5, []])).toBe(false)
    expect(rpcAllowed(pool, 'eth_sendTransaction', [{}])).toBe(false)
    expect(rpcAllowed(pool, 'eth_sendRawTransaction', [await sign(pool)])).toBe(true)
    expect(rpcAllowed(pool, 'eth_sendRawTransaction', [await sign(a.address)])).toBe(false)
    expect(rpcAllowed(pool, 'eth_sendRawTransaction', [await sign(pool, 1n)])).toBe(false)
  })
})
