import type { Draft, Order } from './domain/orders.ts'

const base = process.env.EXPO_PUBLIC_API_URL ?? ''

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(base + path, init)
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new ApiError(res.status, data.error ?? `Request failed (${res.status})`)
  return data as T
}

const post = (body: unknown, headers: Record<string, string> = {}): RequestInit => ({
  method: 'POST',
  headers: { 'content-type': 'application/json', ...headers },
  body: JSON.stringify(body),
})

export const newKey = () => `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`

export async function placeOrder(draft: Draft, key: string, dropReply: boolean, onRetry: () => void, send = call) {
  const attempt = () =>
    send<{ order: Order; replayed: boolean }>('/api/orders', post({ ...draft, dropReply }, { 'idempotency-key': key }))
  try {
    return await attempt()
  } catch (e) {
    // A refusal is final; only a lost reply or a dead connection is worth sending again.
    if (e instanceof ApiError && e.status !== 424) throw e
    onRetry()
    return attempt()
  }
}

export const listOrders = () => call<{ orders: Order[] }>('/api/orders')
export const advanceOrder = (id: string) => call<{ order: Order }>(`/api/orders/${id}/advance`, post({}))
export const choosePickup = (id: string, slot: string) => call<{ order: Order }>(`/api/orders/${id}/pickup`, post({ slot }))
export const resetData = () => call<{ orders: Order[] }>('/api/reset', post({}))
