import assert from 'node:assert/strict'
import { test } from 'node:test'
import { judge, note } from '../src/lib/budget.js'
import { move, visibleRange } from '../src/lib/window.js'

test('only tiles near the screen are in range', () => {
  assert.deepEqual(visibleRange(0, 800, 24), [0, 6])
  assert.deepEqual(visibleRange(1600, 800, 24), [9, 16])
  assert.deepEqual(visibleRange(99999, 800, 24).map((n) => n <= 99999), [true, true])
})

test('the remote stays inside the rows', () => {
  const rows = [{ titles: [1, 2, 3] }, { titles: [1] }]
  assert.deepEqual(move(rows, { row: 0, col: 0 }, 'ArrowLeft'), { row: 0, col: 0 })
  assert.deepEqual(move(rows, { row: 0, col: 2 }, 'ArrowDown'), { row: 1, col: 0 })
})

test('one budget over holds the release', () => {
  assert.equal(judge({ tiles: 40, artKb: 100, dataKb: 7 }).ship, true)
  assert.equal(judge({ tiles: 40, artKb: 900, dataKb: 7 }).ship, false)
})

test('the note names the request, the overrun and the next step', () => {
  const text = note({ tiles: 30, artKb: 648, dataKb: 7 }, { sharp: true, window: true, lazy: true, paged: true, fit: false })
  assert.match(text, /sharper artwork: hold/)
  assert.match(text, /648 KB, budget 240 KB/)
  assert.match(text, /send artwork sized to the tile/)
})
