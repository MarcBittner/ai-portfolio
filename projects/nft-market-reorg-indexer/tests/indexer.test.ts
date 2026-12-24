import type { AddressInfo } from 'node:net'
import { afterAll, beforeAll, beforeEach, describe, expect, it } from 'vitest'
import { createApp } from '../src/app.js'
import { openCache, type Cache } from '../src/cache.js'
import { openDb, type Db } from '../src/db.js'

let db: Db, cache: Cache, base: string, close: () => void

beforeAll(async () => {
  db = await openDb(process.env.DATABASE_URL!)
  cache = await openCache(process.env.REDIS_URL ?? 'redis://127.0.0.1:6379')
  const { app } = await createApp(db, cache)
  const server = app.listen(0)
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`
  close = () => server.close()
})
afterAll(async () => { close(); await cache.close(); await db.end() })
beforeEach(() => call('POST', '/api/reset'))

async function call(method: string, path: string) {
  const res = await fetch(base + path, { method })
  return { status: res.status, body: await res.json() as any }
}
const order = async (id: number) => (await call('GET', '/api/orders')).body.find((o: any) => o.id === id)
const listings = async (query = '') => (await call('GET', `/api/listings?${query}`)).body
const consistent = async () => expect((await call('GET', '/api/audit')).body.differences).toEqual([])

describe('payments', () => {
  it('holds shipping until the payment is deep enough', async () => {
    await call('POST', '/api/orders/1/pay')
    const early = await call('POST', '/api/orders/1/ship')
    expect(early.status).toBe(409)
    expect(early.body.error).toContain('1 of 10 confirmations')
    await call('POST', '/api/chain/mine')
    expect((await call('POST', '/api/orders/1/ship')).body.status).toBe('shipped')
  })

  it('returns an order to awaiting payment when a reorg drops the payment', async () => {
    await call('POST', '/api/orders/1/pay')
    const reorg = await call('POST', '/api/chain/reorg')
    expect(reorg.body.droppedTransactions).toBe(1)
    expect((await order(1)).status).toBe('awaiting payment')
    expect((await call('POST', '/api/orders/1/ship')).status).toBe(409)
    await consistent()
  })

  it('leaves a confirmed payment alone', async () => {
    await call('POST', '/api/orders/1/pay')
    await call('POST', '/api/chain/mine')
    await call('POST', '/api/chain/reorg')
    expect((await order(1)).status).toBe('ready to ship')
  })
})

describe('marketplace', () => {
  it('restores the listing and owner when a reorg drops a sale', async () => {
    const [first] = (await listings()).items
    const owner = async () => (await call('GET', `/api/nfts/${first.token_id}`)).body.owner
    const before = await owner()
    await call('POST', `/api/listings/${first.listing_id}/buy`)
    expect(await owner()).not.toBe(before)
    expect((await listings()).items.map((l: any) => l.listing_id)).not.toContain(first.listing_id)
    await call('POST', '/api/chain/reorg')
    expect(await owner()).toBe(before)
    expect((await listings()).items.map((l: any) => l.listing_id)).toContain(first.listing_id)
    await consistent()
  })

  it('searches, filters and sorts, and caches until the index changes', async () => {
    expect((await listings('search=koi')).items.map((l: any) => l.name)).toEqual(['Copper Koi'])
    expect((await listings('search=%25')).items).toEqual([])
    expect((await listings('collection=Founders&sort=price_desc')).items.map((l: any) => l.name))
      .toEqual(['Summit Pass', 'Orchard Pass', 'Harbor Pass'])
    expect((await listings('maxPrice=0.15')).items).toHaveLength(2)
    expect((await listings('maxPrice=0.15')).cache).toBe('hit')
    await call('POST', '/api/chain/mine')
    expect((await listings('maxPrice=0.15')).cache).toBe('miss')
  })
})

describe('indexer', () => {
  it('applies each event once however often it is delivered', async () => {
    const count = async () => (await db.query('SELECT (SELECT count(*) FROM events) e, (SELECT count(*) FROM bids) b')).rows[0]
    await call('POST', '/api/chain/mine')
    const before = await count()
    const out = (await call('POST', '/api/indexer/redeliver')).body
    expect(out.ignored).toBe(out.delivered)
    expect(out.delivered).toBeGreaterThan(20)
    expect(await count()).toEqual(before)
  })

  it('alerts while behind, then backfills', async () => {
    const paused = (await call('POST', '/api/indexer/pause')).body
    expect(paused.lag).toBe(8)
    expect(paused.alert).toContain('8 blocks behind')
    expect((await call('GET', '/health')).body.status).toBe('degraded')
    const resumed = (await call('POST', '/api/indexer/resume')).body
    expect(resumed.lag).toBe(0)
    expect(resumed.alert).toBeNull()
    await consistent()
  })

  it('reorganises correctly after being paused', async () => {
    await call('POST', '/api/orders/2/pay')
    await call('POST', '/api/indexer/pause')
    await call('POST', '/api/chain/reorg')
    await call('POST', '/api/indexer/resume')
    await consistent()
  })

  it('audit reports a row that does not match the chain', async () => {
    await db.query("UPDATE owners SET owner = 'tampered' WHERE token_id = 1")
    expect((await call('GET', '/api/audit')).body.differences).toHaveLength(1)
  })
})
