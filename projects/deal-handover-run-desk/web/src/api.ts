export async function call<T>(path: string, body: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
      signal: AbortSignal.timeout(45_000) });
  } catch {
    throw new Error("The server did not answer. The handover is kept in this browser. Try again in a moment.");
  }
  if (r.ok) return r.json() as Promise<T>;
  const said = (await r.json().catch(() => null))?.detail;
  throw new Error(typeof said === "string" ? said : `The server refused this (${r.status}). Try again in a moment.`);
}
