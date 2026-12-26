export class Refused extends Error {
  constructor(readonly status: number, message: string, readonly problems: string[] = []) { super(message); }
}

export async function call<T>(path: string, body?: unknown, method = "POST"): Promise<T> {
  const r = await fetch(path, {
    method,
    headers: body ? { "content-type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (r.ok) return r.json() as Promise<T>;
  const detail = (await r.json().catch(() => null))?.detail;
  if (typeof detail === "string") throw new Refused(r.status, detail);
  if (Array.isArray(detail)) throw new Refused(r.status, "Please check what you entered.", detail.map((d) => d.msg));
  throw new Refused(r.status, detail?.message ?? `Request failed (${r.status})`, detail?.problems);
}
