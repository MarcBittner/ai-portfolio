import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { createApp } from '../server/app.js'
import { ART_KB } from '../server/catalog.js'

let server
let base
before(async () => {
  server = createApp('/nonexistent')
  await new Promise((done) => server.listen(0, done))
  base = `http://127.0.0.1:${server.address().port}`
})
after(() => server.close())

const get = (path) => fetch(base + path)

test('health answers', async () => {
  assert.equal((await get('/health')).status, 200)
})

test('rows can be fetched a page at a time', async () => {
  const all = await (await get('/api/rows')).json()
  const first = await (await get('/api/rows?offset=0&limit=4')).json()
  assert.equal(all.rows.length, 16)
  assert.equal(first.rows.length, 4)
  assert.equal(first.total, 16)
})

test('continue watching adds a row with progress', async () => {
  const data = await (await get('/api/rows?continue=1&limit=1')).json()
  assert.equal(data.rows[0].name, 'Continue watching')
  assert.ok(data.rows[0].titles.every((t) => t.progress > 0))
})

test('artwork weighs what its size says', async () => {
  for (const [query, key] of [['', 'full'], ['?fit=1', 'fit'], ['?sharp=1', 'sharpFull'], ['?fit=1&sharp=1', 'sharpFit']]) {
    const body = await (await get(`/api/art/7.svg${query}`)).text()
    assert.equal(body.length, ART_KB[key] * 1024)
  }
})

test('writes and unknown API paths are refused', async () => {
  assert.equal((await fetch(`${base}/api/rows`, { method: 'POST' })).status, 405)
  assert.equal((await get('/api/nope')).status, 404)
})
