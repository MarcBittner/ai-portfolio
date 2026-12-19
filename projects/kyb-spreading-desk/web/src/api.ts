export interface Reply<T> { status: number; ms: number; headers: Record<string, string>; data: T }

export async function call<T = unknown>(method: string, path: string, body?: unknown, headers: Record<string, string> = {}): Promise<Reply<T>> {
  const t0 = performance.now();
  const res = await fetch("/api/v1" + path, {
    method,
    credentials: "same-origin",
    headers: { ...(body !== undefined ? { "content-type": "application/json" } : {}), ...headers },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  let data: unknown = text;
  try { data = JSON.parse(text); } catch { /* keep text */ }
  const h: Record<string, string> = {};
  res.headers.forEach((v, k) => { h[k] = v; });
  return { status: res.status, ms: Math.round(performance.now() - t0), headers: h, data: data as T };
}

export async function ok<T = unknown>(method: string, path: string, body?: unknown, headers: Record<string, string> = {}): Promise<T> {
  const r = await call<T>(method, path, body, headers);
  if (r.status >= 400) throw new Error(typeof r.data === "object" && r.data && "detail" in r.data ? String((r.data as { detail: unknown }).detail) : `HTTP ${r.status}`);
  return r.data;
}
