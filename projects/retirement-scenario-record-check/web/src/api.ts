export type Survivor = 'None' | 'Partial' | 'Full'
export type Scenario = { date: string; survivor: Survivor }
export type Summary = { id: string; title: string; plan: 'Fers' | 'Csrs' }
export type Finding = {
  id: string
  kind: string
  blocking: boolean
  title: string
  detail: string
  document: string | null
  resolved: boolean
  monthlyEffect: number
}
export type Employee = Summary & {
  birthDate: string
  sickLeaveHours: number
  service: { start: string; end: string | null; kind: string; office: string; counted: boolean }[]
  findings: Finding[]
  milestones: { earliest: string; unreduced: string; at62: string }
  legacyExtract: string
}
export type Estimate = {
  date: string
  survivor: Survivor
  eligible: boolean
  rule: string
  age: number
  serviceMonths: number
  high3: number
  ageReductionPercent: number
  monthly: number
  supplementMonthly: number
  survivorMonthly: number
  steps: string[]
}
export type Filing = { form: string; documents: string[]; estimate: Estimate }

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch(path, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!response.ok) {
    const problem = await response.json().catch(() => null)
    throw new Error(problem?.error ?? `The server answered ${response.status}.`)
  }
  return (response.status === 204 ? undefined : await response.json()) as T
}

export const api = {
  employees: () => call<Summary[]>('/api/employees'),
  employee: (id: string) => call<Employee>(`/api/employees/${id}`),
  estimates: (id: string, scenarios: Scenario[]) =>
    call<Estimate[]>(`/api/employees/${id}/estimates`, 'POST', { scenarios }),
  correct: (id: string, finding: string, on: boolean) =>
    call<Employee>(`/api/employees/${id}/corrections/${finding}`, on ? 'PUT' : 'DELETE'),
  file: (id: string, scenario: Scenario) => call<Filing>(`/api/employees/${id}/filing`, 'POST', scenario),
  reset: () => call<void>('/api/reset', 'POST'),
}
