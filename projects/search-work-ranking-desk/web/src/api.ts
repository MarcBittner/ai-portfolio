/** The server is asleep, waking or gone. What the visitor has saved must not be touched. */
export class Away extends Error {
  constructor() {
    super("The server did not answer. It may be waking up. Your list is kept in this browser; try again in a moment.");
  }
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal: AbortSignal.timeout(60_000) } : {
      signal: AbortSignal.timeout(60_000),
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Away();
  }
  if (r.status >= 500) throw new Away();
  if (!r.ok) {
    const detail = (await r.json().catch(() => null))?.detail;
    throw new Error(typeof detail === "string" ? detail : `The request failed (${r.status})`);
  }
  return r.json().catch(() => { throw new Away(); }) as Promise<T>;
}
