export interface Report {
  id: string
  title: string
  team: string
  severity: string
  build: string
  key: string
  question: string
  expected: string
  actual: string
  seen: number
  of: number
  clean_before: number
  closed: boolean
  fault: string
  text: string
  needed: number
}
export interface Try {
  build: string
  key: string
  status: number
  answer: string
  answered_by: string
  faults: string[]
  /** Set when a person read the answer differently from the check. */
  overruled?: boolean
  /** What the check found, kept so that a person can take the change back. */
  checked?: string[]
}
export type State = 'open' | 'confirmed' | 'different' | 'setup' | 'fixed' | 'not-reproduced'
export interface Verdict {
  state: State
  why: string
  seen: number
  of: number
  clean: number
  needed: number
  hidden: number
  other_key: number
  more: number
  try_build: string
  try_key: string
  faults: string[]
  severity: string
  severity_why: string
  duplicate_of: string | null
}
export interface Board {
  verdicts: Record<string, Verdict>
  release: 'yes' | 'no' | 'unknown'
  why: string
}
export interface ReadReport {
  parts: Record<string, string>
  gaps: { part: string; why: string }[]
  seen: number | null
  of: number | null
  secret: boolean
  needed?: number
  hidden?: number
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response
  try {
    r = await fetch(path, body === undefined ? undefined : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  } catch {
    throw new Error('The server did not answer. Your tries are still here. Please press the button again.')
  }
  const data = await r.json().catch(() => null)
  if (!r.ok || data === null) throw new Error(data?.error ?? `The server answered ${r.status}. Please try again.`)
  return data as T
}

export const start = () => call<{ reports: Report[]; model: boolean }>('/api/start')
export const run = (report: string, build: string, key: string, count: number) =>
  call<Try[]>('/api/try', { report, build, key, count })
export const judge = (build: string, runs: Record<string, Try[]>) =>
  call<Board>('/api/board', {
    build,
    runs: Object.fromEntries(
      Object.entries(runs).map(([id, tries]) => [id, tries.map(({ build, key, status, faults }) => ({ build, key, status, faults }))]),
    ),
  })
export const read = (text: string, clean: number) => call<ReadReport>('/api/read', { text, clean })
