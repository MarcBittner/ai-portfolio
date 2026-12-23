export async function call<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({ error: "The server did not answer. It may be waking up; try again." }));
  if (!res.ok) throw new Error(data.error ?? "Request failed");
  return data as T;
}
