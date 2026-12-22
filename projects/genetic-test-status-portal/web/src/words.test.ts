import { describe, expect, it } from 'vitest'
import { nextEvent, range } from './words'

describe('words', () => {
  it('writes the expected date window without shifting a day', () => {
    expect(range('2026-12-29', '2027-01-01')).toBe('Tue, Dec 29 to Fri, Jan 1')
  })

  it('offers no next lab event once results are out', () => {
    expect(nextEvent('Being analyzed')).toBe('RESULTS_RELEASED')
    expect(nextEvent('Results ready')).toBeNull()
  })
})
