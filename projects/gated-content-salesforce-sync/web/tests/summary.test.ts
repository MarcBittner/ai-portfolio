import { describe, expect, it } from 'vitest'
import { advice, headline } from '../src/summary'
import type { Sponsorship } from '../src/types'

const campaign = (over: Partial<Sponsorship>): Sponsorship => ({
  id: 1, sponsor: 'S', title: 'T', lead_goal: 40, delivered: 26, stuck: 6, waiting: 0, not_qualified: 0, expected: 32, days_left: 6, state: 'behind: tickets', ...over,
})

describe('desk wording', () => {
  it('counts stuck leads across sponsorships', () => {
    expect(headline([campaign({}), campaign({ stuck: 1 })])).toContain('7 leads were')
    expect(headline([campaign({ stuck: 0 })])).toBe('Every captured lead is in Salesforce.')
  })

  it('separates a data problem from a demand problem', () => {
    expect(advice(campaign({}))).toContain('Closing 6 tickets')
    expect(advice(campaign({ state: 'behind: demand', delivered: 7, stuck: 1, expected: 16 }))).toBe('8 short even with every ticket closed. It needs promotion.')
  })
})
