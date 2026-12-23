export type Reason = 'new-child' | 'own-health' | 'family-care' | 'bereavement'
export type StateCode = 'cedar' | 'larch' | 'none'

export interface Program {
  weeks: Record<Exclude<Reason, 'bereavement'>, number>
  payRate: number
  weeklyCap: number
  waitingWeekForOwnHealth: boolean
  minMonths: number
}

export interface Rules {
  version: number
  federal: { weeks: number; minMonths: number; minHours: number; minNearbyStaff: number }
  states: Record<Exclude<StateCode, 'none'>, Program>
  company: { parentalFullPayWeeks: number; parentalMinMonths: number; bereavementDays: number }
}

export const STATE_NAMES: Record<StateCode, string> = {
  cedar: 'Cedar (invented state)',
  larch: 'Larch (invented state)',
  none: 'No paid state program',
}

export const REASON_NAMES: Record<Reason, string> = {
  'new-child': 'A new child',
  'own-health': 'My own health',
  'family-care': 'Caring for a family member',
  bereavement: 'A death in the family',
}

// Federal thresholds follow 29 U.S.C. 2611 and 2612, simplified. State and company numbers are invented.
export const STARTING_RULES: Rules = {
  version: 1,
  federal: { weeks: 12, minMonths: 12, minHours: 1250, minNearbyStaff: 50 },
  states: {
    cedar: { weeks: { 'new-child': 12, 'own-health': 12, 'family-care': 8 }, payRate: 0.8, weeklyCap: 1400, waitingWeekForOwnHealth: true, minMonths: 3 },
    larch: { weeks: { 'new-child': 8, 'own-health': 6, 'family-care': 4 }, payRate: 0.6, weeklyCap: 900, waitingWeekForOwnHealth: false, minMonths: 6 },
  },
  company: { parentalFullPayWeeks: 8, parentalMinMonths: 6, bereavementDays: 5 },
}
