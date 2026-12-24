export class Refused extends Error {
  /** status 0: no answer at all */
  constructor(public status: number, public problems: string[]) { super(problems.join(" ")); }
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Refused(0, []); }
  const d = await r.json().catch(() => null);
  if (!r.ok || !d) throw new Refused(r.status, d?.problems ?? []);
  return d as T;
}
