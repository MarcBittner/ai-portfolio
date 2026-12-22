export async function api<T>(path: string, post?: unknown): Promise<T> {
  const res = await fetch(path, post === undefined ? undefined : { method: "POST", body: JSON.stringify(post) });
  if (!res.ok) throw new Error((await res.json().catch(() => null))?.error ?? `request failed (${res.status})`);
  return res.json();
}
