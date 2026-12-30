export async function call<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
  if (!res.ok) throw new Error(res.status === 422 ? "A value is out of range." : `The server answered ${res.status}. Reload and try again.`);
  return res.json();
}
