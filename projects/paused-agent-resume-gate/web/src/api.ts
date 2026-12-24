function workspace(): string {
  const fresh = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
  try {
    const kept = localStorage.getItem("workspace") ?? fresh();
    localStorage.setItem("workspace", kept);
    return kept;
  } catch {
    return fresh();
  }
}
const id = workspace();

export async function call<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "x-workspace": id, ...(body === undefined ? {} : { "content-type": "application/json" }) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const d = await r.json().catch(() => null);
  if (r.ok) return d as T;
  const detail = d?.detail;
  if (Array.isArray(detail)) {
    throw new Error(detail.slice(0, 3).map((e) => `${e.loc.slice(1).join(" ")}: ${e.msg}`).join(". "));
  }
  throw new Error(detail ?? `The request failed (${r.status})`);
}
