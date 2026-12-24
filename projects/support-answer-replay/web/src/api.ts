export async function call<T>(path: string, body?: unknown, method = "POST"): Promise<T> {
  const form = body instanceof FormData;
  const response = await fetch(path, {
    method,
    headers: body && !form ? { "content-type": "application/json" } : undefined,
    body: form ? body : body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new Error(problem(data?.detail) ?? `The server answered ${response.status}`);
  return data as T;
}

export const get = <T,>(path: string) => call<T>(path, undefined, "GET");

function problem(detail: unknown): string | undefined {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d) => `${(d.loc ?? []).at(-1) ?? "input"}: ${d.msg}`).join("; ");
}
