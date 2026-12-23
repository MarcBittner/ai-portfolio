export interface Cell {
  name: string
  supplier: string
  chemistry: string
  temperatureC: number
  chargeCRate: number
  retentionPct: number
  resistanceGrowthPct: number
  kneeCycle: number | null
  endOfLifeCycle: number | null
  dropoutCycles: number[]
}
export interface Fade { cell: string; cycles: number[]; retentionPct: number[] }
export interface Trace {
  seconds: number[]
  volts: number[]
  amps: number[]
  samplesInWindow: number
  dipMv: number
  dipShownMv: number
  dipAtSeconds: number
}
export interface Curve { cycle: number; volts: number[]; dqDv: number[] }
export interface Finding { cell: string; cycleNumber: number; note: string }
export type Method = 'MIN_MAX' | 'EVERY_NTH'

export async function gql<T>(query: string, variables: Record<string, unknown> = {}): Promise<T> {
  const res = await fetch('/graphql', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, variables }),
  })
  const body = await res.json().catch(() => null)
  if (body?.errors?.length) throw new Error(body.errors[0].message)
  if (!res.ok || !body) throw new Error(`The server answered ${res.status}. Try again in a moment.`)
  return body.data as T
}

export const OVERVIEW = `{
  cells { name supplier chemistry temperatureC chargeCRate retentionPct resistanceGrowthPct kneeCycle endOfLifeCycle dropoutCycles }
  findings { cell cycleNumber note }
}`
export const FADE = `query($cells: [String!]!) { fade(cells: $cells) { cell cycles retentionPct } }`
export const TRACE = `query($cell: String!, $cycle: Int!, $start: Float, $end: Float, $method: Method) {
  trace(cell: $cell, cycle: $cycle, start: $start, end: $end, method: $method) {
    seconds volts amps samplesInWindow dipMv dipShownMv dipAtSeconds
  }
}`
export const DQDV = `query($cell: String!, $cycles: [Int!]!) { dqDv(cell: $cell, cycles: $cycles) { cycle volts dqDv } }`
export const SAVE = `mutation($cell: String!, $cycle: Int!, $note: String!) {
  saveFinding(cell: $cell, cycle: $cycle, note: $note) { finding { cell } }
}`
