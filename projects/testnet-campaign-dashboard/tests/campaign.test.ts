import { describe, expect, it } from 'vitest'
import { points, stepsDone } from '../src/shared/campaign.js'

describe('points', () => {
  it('caps each action so volume farming stops paying', () => {
    expect(points({ swap: { count: 50, amount: 10_000_000 } })).toBe(100)
  })
  it('pays the loop bonus once', () => {
    expect(points({ loop: { count: 3, amount: 900 } })).toBe(150)
  })
  it('marks a step only from indexed actions', () => {
    expect(stepsDone({ claim: { count: 1, amount: 10_000 }, stake: { count: 1, amount: 5 } })).toEqual([true, true, false, true, false])
  })
})
