import { describe, expect, it } from 'vitest'
import { addScans, cardCount } from './scan'

describe('addScans', () => {
  it('uppercases, splits and ignores repeats', () => {
    expect(addScans(['PC-000001'], ' pc-000002, PC-000001\nPC-000003 ')).toEqual(['PC-000001', 'PC-000002', 'PC-000003'])
  })
  it('ignores an empty entry', () => {
    expect(addScans([], '   ')).toEqual([])
  })
})

describe('cardCount', () => {
  it('agrees in number', () => {
    expect([cardCount(1), cardCount(7)]).toEqual(['1 card', '7 cards'])
  })
})
