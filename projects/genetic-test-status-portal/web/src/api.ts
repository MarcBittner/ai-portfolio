export type Summary = { id: number; firstName: string; lastName: string; testName: string; stage: string; needs: string }
export type Step = { label: string; done: boolean; current: boolean }
export type PatientView = {
  id: number; firstName: string; testName: string; clinic: string; headline: string; detail: string; steps: Step[]
  expectedFrom: string | null; expectedTo: string | null; action: 'redraw' | 'counselor' | null; slots: string[]; booked: string | null
}
export type EventLine = { eventId: string; type: string; sampleNo: number; outcome: string; receivedAt: string }
export type CareView = {
  id: number; patient: string; testName: string; stage: string; sampleNo: number; needs: string
  events: EventLine[]
  messages: { body: string; sent: boolean }[]
  access: { actor: string; action: string; at: string }[]
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body === undefined ? undefined : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(`The service answered ${res.status}. Please try again.`)
  return res.json() as Promise<T>
}
