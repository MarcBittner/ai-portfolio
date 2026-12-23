export async function call<T>(path: string, body?: unknown, post = body !== undefined): Promise<T> {
  const r = await fetch(path, post ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body ?? {}) } : undefined);
  const data = await r.json();
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Request failed");
  return data as T;
}
