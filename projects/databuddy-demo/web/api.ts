export async function api<T = any>(path: string, body?: unknown, headers: Record<string, string> = {}): Promise<{ status: number; data: T; headers: Headers; ms: number }> {
  const t = performance.now();
  const res = await fetch(path, body === undefined ? { headers } : { method: "POST", headers: { "content-type": "application/json", ...headers }, body: JSON.stringify(body) });
  let data: any = null;
  try { data = await res.json(); } catch { data = null; }
  return { status: res.status, data, headers: res.headers, ms: performance.now() - t };
}
export const nf = (n: number) => Math.round(n).toLocaleString("en-US");
export const f1 = (n: number) => n.toFixed(1);
