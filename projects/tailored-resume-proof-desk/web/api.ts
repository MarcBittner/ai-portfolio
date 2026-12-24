import type { Desk } from '../src/core/desk.ts'
import type { Wording } from '../src/server/model.ts'

export type { Wording }

export class Refused extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

const KEY = 'tailored-resume-proof-desk'

// randomUUID is missing on plain http, where a developer may open the page on a phone.
function newId(): string {
  const b = crypto.getRandomValues(new Uint8Array(16))
  b[6] = (b[6]! & 0x0f) | 0x40
  b[8] = (b[8]! & 0x3f) | 0x80
  const hex = Array.from(b, (n) => n.toString(16).padStart(2, '0')).join('')
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join('-')
}

let id = ''
/** True when this browser has been here before. */
export let returning = false
try {
  id = localStorage.getItem(KEY) ?? ''
  returning = id !== ''
} catch {
  // Storage is blocked: the sample then lasts as long as the page.
}
if (!id) {
  id = newId()
  try {
    localStorage.setItem(KEY, id)
  } catch {
    // As above.
  }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response
  try {
    res = await fetch(`/api${path}`, {
      method,
      headers: { 'x-workspace': id, ...(body !== undefined && { 'content-type': 'application/json' }) },
      ...(body !== undefined && { body: JSON.stringify(body) }),
    })
  } catch {
    throw new Refused(0, 'The server could not be reached. Try again.')
  }
  const data = (await res.json().catch(() => null)) as (T & { error?: string }) | null
  if (!res.ok || !data) throw new Refused(res.status, data?.error ?? 'The server gave no answer that can be read. Try again.')
  return data
}

/** The server sleeps when nobody visits, so the first call may meet it while it wakes. */
export async function open(): Promise<Desk> {
  for (let attempt = 0; ; attempt++) {
    try {
      return await call<Desk>('GET', '/desk')
    } catch (e) {
      const waking = e instanceof Refused && (e.status === 0 || e.status >= 500)
      if (!waking || attempt === 4) throw e
      await new Promise((r) => setTimeout(r, 1000 * (attempt + 1)))
    }
  }
}

export const reset = () => call<Desk>('POST', '/reset')
export const addCopy = (job: { title: string; employer: string; posting: string }) => call<Desk>('POST', '/copies', job)
export const saveLine = (copy: number, line: number, to: { text: string; leftOut: boolean; origin: 'app' | 'you'; version: number }) =>
  call<Desk>('PUT', `/copies/${copy}/lines/${line}`, to)
export const wording = (copy: number, line: number) => call<Wording>('POST', `/copies/${copy}/lines/${line}/wording`)
export const send = (copy: number, versions: Record<string, number>) => call<Desk>('POST', `/copies/${copy}/send`, { versions })
export const correct = (line: number, to: { text: string; rev: number }) => call<Desk>('PUT', `/resume/${line}`, to)
