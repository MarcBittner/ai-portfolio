export class ApiError extends Error {}

let csrf = ''

let queue: Promise<unknown> = Promise.resolve()

// One request at a time: a request still in flight during sign-out can otherwise write the signed-in session back.
export function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const next = queue.then(() => send<T>(path, method, body))
  queue = next.catch(() => undefined)
  return next
}

async function send<T>(path: string, method: string, body?: unknown, retry = true): Promise<T> {
  const response = await fetch(`/api/${path}`, {
    method,
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', 'X-CSRF-TOKEN': csrf },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  // The token goes stale when the session expires or changes underneath an open page: fetch the current one and try once more.
  if (response.status === 419 && retry) {
    await send('session', 'GET', undefined, false)
    return send<T>(path, method, body, false)
  }
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    const fields = data.errors ? Object.values(data.errors as Record<string, string[]>).flat().join(' ') : ''
    throw new ApiError(fields || data.message || `Request failed (${response.status})`)
  }
  if (data.csrf) csrf = data.csrf
  return data as T
}
