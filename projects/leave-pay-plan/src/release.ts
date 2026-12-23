import { planLeave, type Plan, type Request } from './plan'
import { REASON_NAMES, type Reason, type Rules, type StateCode } from './rules'

export interface Change {
  cedarHealthWeeks: number
  larchPayRate: number
  companyParentalWeeks: number
  federalMinHours: number
}

export const currentValues = (r: Rules): Change => ({
  cedarHealthWeeks: r.states.cedar.weeks['own-health'],
  larchPayRate: Math.round(r.states.larch.payRate * 100),
  companyParentalWeeks: r.company.parentalFullPayWeeks,
  federalMinHours: r.federal.minHours,
})

const BOUNDS: Record<keyof Change, [number, number]> = {
  cedarHealthWeeks: [0, 26],
  larchPayRate: [0, 100],
  companyParentalWeeks: [0, 26],
  federalMinHours: [0, 4000],
}

export function parseChange(body: unknown): Change | string {
  const b = (body ?? {}) as Record<string, unknown>
  for (const [key, [low, high]] of Object.entries(BOUNDS)) {
    const v = b[key]
    if (typeof v !== 'number' || !Number.isInteger(v) || v < low || v > high) return `${key} must be a whole number from ${low} to ${high}.`
  }
  return b as unknown as Change
}

export function applyChange(rules: Rules, c: Change): Rules {
  const next = structuredClone(rules)
  next.version += 1
  next.states.cedar.weeks['own-health'] = c.cedarHealthWeeks
  next.states.larch.payRate = c.larchPayRate / 100
  next.company.parentalFullPayWeeks = c.companyParentalWeeks
  next.federal.minHours = c.federalMinHours
  return next
}

export interface SampleCase { id: string; label: string; request: Request }

export function sampleCases(): SampleCase[] {
  const reasons: Reason[] = ['new-child', 'own-health', 'family-care']
  const states: StateCode[] = ['cedar', 'larch', 'none']
  const people = [
    { who: 'long-serving, full time', monthsEmployed: 48, hoursLastYear: 2000, weeklyPay: 2200 },
    { who: 'long-serving, part time', monthsEmployed: 30, hoursLastYear: 1300, weeklyPay: 900 },
    { who: 'hired 8 months ago', monthsEmployed: 8, hoursLastYear: 1350, weeklyPay: 1600 },
  ]
  return reasons.flatMap((reason) =>
    states.flatMap((state) =>
      people.map((p, i) => ({
        id: `${reason}-${state}-${i}`,
        label: `${REASON_NAMES[reason]}, ${state === 'none' ? 'no paid program' : state === 'cedar' ? 'Cedar' : 'Larch'}, ${p.who}`,
        request: { reason, state, firstDay: '2027-03-01', weeks: 12, monthsEmployed: p.monthsEmployed, hoursLastYear: p.hoursLastYear, nearbyStaff: 120, weeklyPay: p.weeklyPay },
      })),
    ),
  )
}

export interface Difference { id: string; label: string; before: string; after: string; worse: boolean }

const summary = (p: Plan) => `${p.protectedWeeks} protected, ${p.paidWeeks} paid, $${p.totalPay.toLocaleString('en-US')}`

export function compare(before: Rules, after: Rules): { checked: number; differences: Difference[] } {
  const cases = sampleCases()
  const differences = cases.flatMap((s) => {
    const a = planLeave(s.request, before)
    const b = planLeave(s.request, after)
    if (summary(a) === summary(b)) return []
    const worse = b.protectedWeeks < a.protectedWeeks || b.totalPay < a.totalPay
    return [{ id: s.id, label: s.label, before: summary(a), after: summary(b), worse }]
  })
  differences.sort((x, y) => Number(y.worse) - Number(x.worse))
  return { checked: cases.length, differences }
}
