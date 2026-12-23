import { describe, expect, it } from 'vitest'
import { createApp } from '../src/app'
import { parseRequest, planLeave, type Plan, type Request } from '../src/plan'
import { applyChange, compare, currentValues, sampleCases } from '../src/release'
import { STARTING_RULES } from '../src/rules'

const base: Request = { reason: 'new-child', state: 'cedar', firstDay: '2027-03-01', weeks: 16, monthsEmployed: 26, hoursLastYear: 1900, nearbyStaff: 140, weeklyPay: 1900 }
const plan = (over: Partial<Request> = {}) => planLeave({ ...base, ...over }, STARTING_RULES)

describe('plan', () => {
  it('stacks state pay and the company top-up', () => {
    const p = plan()
    expect(p.weeks[0]).toMatchObject({ stateP: 1400, company: 500, protected: true })
    expect(p.weeks[8]).toMatchObject({ stateP: 1400, company: 0 })
    expect(p).toMatchObject({ protectedWeeks: 12, paidWeeks: 12, totalPay: 12 * 1400 + 8 * 500 })
    expect(p.needsPerson.join()).toContain('4 weeks')
  })

  it('leaves the waiting week of a health leave unpaid but protected', () => {
    const p = plan({ reason: 'own-health', weeks: 13 })
    expect(p.weeks[0]).toMatchObject({ stateP: 0, protected: true })
    expect(p.weeks[12]).toMatchObject({ stateP: 1400, protected: true })
  })

  it('says why federal protection does not apply', () => {
    const p = plan({ state: 'none', monthsEmployed: 8 })
    expect(p.protectedWeeks).toBe(0)
    expect(p.reasons[0]).toContain('12 months of service')
    expect(p.tasks.map((t) => t.what)).not.toContain('Send proof of birth or placement')
  })

  it('sends near-threshold hours to a person', () => {
    expect(plan({ hoursLastYear: 1260 }).needsPerson[0]).toContain('payroll')
  })

  it('pays five working days of bereavement', () => {
    expect(plan({ reason: 'bereavement', weeks: 2 })).toMatchObject({ paidWeeks: 1, totalPay: 1900, protectedWeeks: 1 })
  })

  it('dates the notice 30 days ahead', () => {
    expect(plan().tasks[0]?.by).toBe('2027-01-30')
  })

  it('rejects bad input', () => {
    expect(parseRequest({ ...base, weeks: 400 })).toContain('weeks')
    expect(parseRequest({ ...base, firstDay: 'soon' })).toContain('first day')
    expect(parseRequest(null)).toBe('Pick a reason.')
  })
})

describe('rule release', () => {
  const app = () => createApp()
  const values = currentValues(STARTING_RULES)

  it('reports only the cases a change moves', () => {
    const next = applyChange(STARTING_RULES, { ...values, cedarHealthWeeks: 10 })
    const { checked, differences } = compare(STARTING_RULES, next)
    expect(checked).toBe(sampleCases().length)
    expect(differences.length).toBeGreaterThan(0)
    expect(differences.every((d) => d.id.startsWith('own-health-cedar'))).toBe(true)
    expect(differences.some((d) => d.worse)).toBe(true)
  })

  it('will not publish a cut without a sign-off note, then applies it', () => {
    const handle = app()
    const cut = { ...values, companyParentalWeeks: 4 }
    expect(handle('POST', '/api/publish', cut).status).toBe(409)
    expect(handle('POST', '/api/publish', { ...cut, note: 'Approved by Legal, budget' }).status).toBe(200)
    const after = handle('POST', '/api/plan', base).body as Plan
    expect(after.totalPay).toBe(12 * 1400 + 4 * 500)
    handle('POST', '/api/reset', {})
    expect((handle('POST', '/api/plan', base).body as Plan).totalPay).toBe(12 * 1400 + 8 * 500)
  })

  it('refuses an empty publish', () => {
    expect(app()('POST', '/api/publish', values).status).toBe(409)
  })
})
