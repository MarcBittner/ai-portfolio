function deskId() {
  let id = sessionStorage.getItem("desk");
  if (!id) {
    id = Math.random().toString(36).slice(2, 12);
    sessionStorage.setItem("desk", id);
  }
  return id;
}

export async function api<T>(path: string, body?: unknown, headers: Record<string, string> = {}): Promise<{ status: number; data: T }> {
  const res = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "x-desk-id": deskId(), "content-type": "application/json", ...headers },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return { status: res.status, data: (await res.json()) as T };
}
