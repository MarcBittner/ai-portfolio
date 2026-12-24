export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server did not answer. Your work is kept in this browser. Try again.");
  }
  if (r.ok) return r.json() as Promise<T>;
  const detail = (await r.json().catch(() => null))?.detail;
  if (Array.isArray(detail)) {
    const { loc, msg } = detail[0] ?? {};
    throw new Error(`${String(loc?.at(-1) ?? "input").replaceAll("_", " ")}: ${msg ?? "not valid"}`);
  }
  throw new Error(detail ?? `The request failed (${r.status}).`);
}
