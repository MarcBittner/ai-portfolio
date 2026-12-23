export async function call<T>(path: string, key?: string, body?: unknown, method = body ? "POST" : "GET"): Promise<T> {
  const headers: Record<string, string> = {};
  if (key) headers["x-api-key"] = key;
  if (body) headers["content-type"] = "application/json";
  const r = await fetch(path, { method, headers, body: body ? JSON.stringify(body) : undefined });
  if (!r.ok) {
    const detail = (await r.json().catch(() => null))?.detail;
    throw new Error(`${r.status}: ${typeof detail === "string" ? detail : "request failed"}`);
  }
  return r.json() as Promise<T>;
}
