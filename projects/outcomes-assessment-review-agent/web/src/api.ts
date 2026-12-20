const KEY = "visitor-id";
const visitor = (): string => {
  let v = localStorage.getItem(KEY);
  if (!v) {
    v = Math.random().toString(36).slice(2, 12);
    localStorage.setItem(KEY, v);
  }
  return v;
};

export async function api<T>(url: string, body?: unknown): Promise<T> {
  const r = await fetch(url, {
    method: body === undefined ? "GET" : "POST",
    headers: { "x-visitor-id": visitor(), "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await r.json();
  if (!r.ok) throw new Error(data.detail ?? String(r.status));
  return data as T;
}
