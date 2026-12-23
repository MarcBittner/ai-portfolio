export type Location = { id: number; name: string; kind: 'office' | 'ship'; minStock: number; onHand: number; incoming: number }
export type Transfer = { id: number; fromId: number; fromName: string; toId: number; toName: string; sentBy: string; dispatchedAt: string; cards: number; serials: string[] }
export type Overview = { totals: { onHand: number; inTransit: number; missing: number; destroyed30: number }; locations: Location[]; transfers: Transfer[]; missing: Movement[] }
export type Movement = { id: number; serial: string; action: string; fromName: string | null; toName: string | null; transferId: number | null; actor: string; note: string | null; at: string }
export type Problem = { serial: string; reason: string }
export type Action = 'Receive' | 'Dispatch' | 'CheckIn' | 'Destroy'

export class ApiError extends Error {
  constructor(message: string, readonly problems: Problem[] = []) {
    super(message)
  }
}

export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  }).catch(() => {
    throw new ApiError('No connection. Nothing was saved.')
  })
  if (!res.ok) {
    const data = await res.json().catch(() => ({}))
    throw new ApiError(data.error ?? `The server answered ${res.status}.`, data.problems)
  }
  return (res.status === 204 ? undefined : await res.json()) as T
}

export const when = (iso: string) => new Date(iso).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
