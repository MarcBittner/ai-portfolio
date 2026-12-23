import { type Reason, type Rules, type StateCode } from './rules'

export interface Request {
  reason: Reason
  state: StateCode
  firstDay: string
  weeks: number
  monthsEmployed: number
  hoursLastYear: number
  nearbyStaff: number
  weeklyPay: number
}

export interface Week { number: number; starts: string; protected: boolean; stateP: number; company: number }
export interface Task { what: string; to: string; by: string }

export interface Plan {
  weeks: Week[]
  protectedWeeks: number
  paidWeeks: number
  totalPay: number
  headline: string
  reasons: string[]
  tasks: Task[]
  needsPerson: string[]
}

export const addDays = (iso: string, days: number): string =>
  new Date(Date.parse(`${iso}T00:00:00Z`) + days * 86_400_000).toISOString().slice(0, 10)

const money = (n: number) => `$${Math.round(n).toLocaleString('en-US')}`
const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`

export function planLeave(r: Request, rules: Rules): Plan {
  const reasons: string[] = []
  const needsPerson: string[] = []
  const f = rules.federal
  const bereaved = r.reason === 'bereavement'

  let federalWeeks = 0
  if (bereaved) {
    reasons.push('Federal family leave law does not cover bereavement. Company policy applies.')
  } else {
    const missing = [
      r.monthsEmployed < f.minMonths && `${f.minMonths} months of service`,
      r.hoursLastYear < f.minHours && `${f.minHours.toLocaleString('en-US')} hours worked in the past year`,
      r.nearbyStaff < f.minNearbyStaff && `${f.minNearbyStaff} coworkers within 75 miles`,
    ].filter(Boolean)
    if (missing.length === 0) {
      federalWeeks = f.weeks
      reasons.push(`Federal law holds your job for up to ${f.weeks} weeks. It does not pay you.`)
    } else {
      reasons.push(`Federal job protection does not apply yet. It needs ${missing.join(' and ')}.`)
    }
    if (Math.abs(r.hoursLastYear - f.minHours) <= 60) {
      needsPerson.push('Your hours are close to the federal limit. Someone will check them against payroll.')
    }
  }

  const program = r.state === 'none' || bereaved ? undefined : rules.states[r.state]
  let stateWeeks = 0
  let stateWeekly = 0
  let waiting = 0
  if (program && r.reason !== 'bereavement') {
    if (r.monthsEmployed >= program.minMonths) {
      stateWeeks = program.weeks[r.reason]
      stateWeekly = Math.round(Math.min(r.weeklyPay * program.payRate, program.weeklyCap))
      waiting = program.waitingWeekForOwnHealth && r.reason === 'own-health' ? 1 : 0
      reasons.push(`Your state pays ${money(stateWeekly)} a week for up to ${plural(stateWeeks, 'week')} and holds your job while it pays.`)
      if (waiting) reasons.push('The first week of a health leave is a waiting week. The state does not pay it.')
    } else {
      reasons.push(`Your state program needs ${program.minMonths} months of service.`)
    }
  }

  const c = rules.company
  const topUpWeeks = r.reason === 'new-child' && r.monthsEmployed >= c.parentalMinMonths ? c.parentalFullPayWeeks : 0
  if (topUpWeeks) reasons.push(`The company tops your pay up to 100% for the first ${plural(topUpWeeks, 'week')} of parental leave.`)
  if (bereaved) reasons.push(`The company pays ${c.bereavementDays} working days of bereavement leave.`)

  const weeks: Week[] = []
  for (let n = 1; n <= r.weeks; n++) {
    const stateP = n > waiting && n <= stateWeeks + waiting ? stateWeekly : 0
    let company = 0
    if (n <= topUpWeeks) company = r.weeklyPay - stateP
    if (bereaved) company = Math.round((r.weeklyPay * Math.max(0, Math.min(5, c.bereavementDays - (n - 1) * 5))) / 5)
    weeks.push({
      number: n,
      starts: addDays(r.firstDay, (n - 1) * 7),
      protected: n <= federalWeeks || n <= (stateWeeks ? stateWeeks + waiting : 0) || (bereaved && company > 0),
      stateP,
      company,
    })
  }

  const protectedWeeks = weeks.filter((w) => w.protected).length
  const paidWeeks = weeks.filter((w) => w.stateP + w.company > 0).length
  const totalPay = weeks.reduce((sum, w) => sum + w.stateP + w.company, 0)
  if (protectedWeeks < r.weeks) {
    needsPerson.push(`${plural(r.weeks - protectedWeeks, 'week')} of this leave ${r.weeks - protectedWeeks === 1 ? 'has' : 'have'} no job protection under these rules. Talk to a leave specialist before you set dates.`)
  }

  const tasks: Task[] = [
    { what: 'Tell your employer your dates', to: 'Your manager or HR', by: bereaved ? r.firstDay : addDays(r.firstDay, -30) },
  ]
  if (stateWeeks) tasks.push({ what: 'File the state pay claim', to: 'State leave program', by: addDays(r.firstDay, 30) })
  if (!bereaved && (federalWeeks || stateWeeks)) {
    tasks.push(
      r.reason === 'new-child'
        ? { what: 'Send proof of birth or placement', to: 'HR', by: addDays(r.firstDay, 30) }
        : { what: 'Send the medical certification', to: 'HR', by: addDays(r.firstDay, 15) },
    )
  }
  tasks.push({ what: 'Confirm your return date', to: 'Your manager or HR', by: addDays(r.firstDay, r.weeks * 7 - 14 > 0 ? r.weeks * 7 - 14 : 0) })

  const headline = `${plural(r.weeks, 'week')} away: your job is protected for ${protectedWeeks}, you are paid for ${paidWeeks}, about ${money(totalPay)} before tax.`
  return { weeks, protectedWeeks, paidWeeks, totalPay, headline, reasons, tasks, needsPerson }
}

const LIMITS: Record<'weeks' | 'monthsEmployed' | 'hoursLastYear' | 'nearbyStaff' | 'weeklyPay', [number, number]> = {
  weeks: [1, 26],
  monthsEmployed: [0, 600],
  hoursLastYear: [0, 4000],
  nearbyStaff: [1, 1_000_000],
  weeklyPay: [0, 100_000],
}

export function parseRequest(body: unknown): Request | string {
  const b = (body ?? {}) as Record<string, unknown>
  if (!['new-child', 'own-health', 'family-care', 'bereavement'].includes(b.reason as string)) return 'Pick a reason.'
  if (!['cedar', 'larch', 'none'].includes(b.state as string)) return 'Pick a state.'
  if (typeof b.firstDay !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(b.firstDay) || Number.isNaN(Date.parse(b.firstDay))) return 'Enter the first day away.'
  for (const [key, [low, high]] of Object.entries(LIMITS)) {
    const v = b[key]
    if (typeof v !== 'number' || !Number.isFinite(v) || v < low || v > high) return `${key} must be between ${low} and ${high}.`
  }
  if (!Number.isInteger(b.weeks)) return 'weeks must be a whole number.'
  return b as unknown as Request
}
