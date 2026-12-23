import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import type { AddressInfo } from 'node:net'
import { app } from '../server/app.ts'
import { Store } from '../server/store.ts'
import { ApiError, placeOrder } from '../src/api.ts'
import { dishes, zones } from '../src/domain/menu.ts'
import { describe } from '../src/domain/orders.ts'
import { fit, quote } from '../src/domain/rules.ts'

const store = new Store()
const server = app('/nonexistent', store)
let url = ''
before(() => new Promise<void>((done) => server.listen(0, () => { url = `http://127.0.0.1:${(server.address() as AddressInfo).port}`; done() })))
after(() => { server.close() })

const draft = { restaurantId: 'harbor', zoneId: 'midtown', lines: [{ dishId: 'scallops', qty: 2 }] }
const post = (path: string, body: unknown, key = 'k') =>
  fetch(url + path, { method: 'POST', headers: { 'idempotency-key': key }, body: JSON.stringify(body) })

test('a dish is blocked when the trip is longer than it holds', () => {
  const scallops = dishes.find((d) => d.id === 'scallops')!
  assert.deepEqual(fit(scallops, 'midtown'), { margin: 18, fit: 'holds' })
  assert.deepEqual(fit(scallops, 'lakeside'), { margin: -1, fit: 'too far' })
  assert.deepEqual(quote('harbor', 'hills', draft.lines).tooFar, ['Seared scallops'])
  assert.equal(zones.length, 3)
})

test('the basket charges a deposit per vessel and follows the most delicate dish', () => {
  const q = quote('harbor', 'midtown', [{ dishId: 'scallops', qty: 2 }, { dishId: 'chowder', qty: 1 }])
  assert.deepEqual([q.vessels, q.food, q.deposit, q.total, q.holdMin], [3, 86, 18, 104, 45])
})

test('a lost reply and a retry make one order', async () => {
  store.reset()
  const count = store.orders.length
  let retried = false
  const send = async (path: string, init?: RequestInit) => {
    const res = await fetch(url + path, init)
    const data: any = await res.json()
    if (!res.ok) throw new ApiError(res.status, data.error)
    return data
  }
  const result = await placeOrder(draft, 'weak-1', true, () => { retried = true }, send as any)
  assert.equal(retried, true)
  assert.equal(result.replayed, true)
  assert.equal(store.orders.length, count + 1)
})

test('the server refuses what the screen would not allow', async () => {
  assert.equal((await post('/api/orders', { ...draft, zoneId: 'hills' }, 'a')).status, 422)
  assert.equal((await post('/api/orders', { ...draft, lines: [] }, 'b')).status, 422)
  assert.equal((await post('/api/orders', { ...draft, lines: [{ dishId: 'ragu', qty: 1 }] }, 'c')).status, 422)
  assert.equal((await fetch(`${url}/api/orders`, { method: 'POST', body: '{}' })).status, 400)
  assert.equal((await fetch(`${url}/api/orders`, { method: 'POST', headers: { 'idempotency-key': 'd' }, body: 'no' })).status, 400)
  assert.equal((await fetch(`${url}/../../etc/passwd`)).status, 404)
})

test('vessels cannot be closed out before a pickup time is chosen', async () => {
  store.reset()
  assert.equal((await post('/api/orders/T-103/advance', {})).status, 409)
  assert.equal((await post('/api/orders/T-103/pickup', { slot: 'whenever' })).status, 422)
  assert.equal((await post('/api/orders/T-103/pickup', { slot: 'Tomorrow 9 to 11 am' })).status, 200)
  assert.equal((await post('/api/orders/T-103/advance', {})).status, 200)
  assert.equal((await post('/api/orders/T-103/advance', {})).status, 409)
})

test('time left counts down as the order moves', () => {
  const base = { id: 'x', ...draft }
  assert.deepEqual([2, 3, 4].map((stage) => describe({ ...base, stage }).holdLeft), [45, 37, 18])
})
