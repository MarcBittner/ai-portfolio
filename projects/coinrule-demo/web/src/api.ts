const KEY = 'rule-run-desk-session';

function sessionId(): string {
  let s = sessionStorage.getItem(KEY);
  if (!s) {
    const bytes = new Uint8Array(16);
    crypto.getRandomValues(bytes);
    s = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
    sessionStorage.setItem(KEY, s);
  }
  return s;
}

export class ApiError extends Error {
  constructor(public status: number, message: string, public errors?: string[]) {
    super(message);
  }
}

export async function api<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method,
    headers: { 'content-type': 'application/json', 'x-session': sessionId() },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) {
    const errors = (data as { errors?: string[] } | null)?.errors;
    const msg = (data as { error?: string } | null)?.error ?? res.statusText;
    throw new ApiError(res.status, errors?.length ? `${msg}: ${errors.join('; ')}` : msg, errors);
  }
  return data as T;
}
