export class Refused extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, { signal: AbortSignal.timeout(30_000), ...(body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }) });
  } catch {
    throw new Refused("The server did not answer. Check the connection and load the page again before you repeat a step.", 0);
  }
  const j = await r.json().catch(() => null);
  if (!r.ok || !j) throw new Refused(j?.error ?? "The server gave no readable answer. Please try again.", r.status);
  return j as T;
}
