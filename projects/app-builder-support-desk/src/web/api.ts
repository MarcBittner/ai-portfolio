const KEY = "desk-session";

function session(): string {
  let id = localStorage.getItem(KEY);
  if (!id) {
    id = `v-${Math.random().toString(36).slice(2)}${Date.now().toString(36)}`;
    localStorage.setItem(KEY, id);
  }
  return id;
}

export async function api<T>(path: string, payload?: unknown): Promise<T> {
  const res = await fetch(path, {
    method: payload === undefined ? "GET" : "POST",
    headers: { "x-session": session(), "content-type": "application/json" },
    body: payload === undefined ? undefined : JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({ error: "The server did not answer." }));
  if (!res.ok) throw new Error((data as { error?: string }).error ?? "Request failed.");
  return data as T;
}
