export class Refused extends Error {
  /** status 0: no answer at all */
  constructor(public status: number, public problems: string[]) { super(problems.join(" ")); }
  get lines(): string[] {
    return this.problems.length ? this.problems : [this.status ? `The server answered ${this.status}.` : "The server did not answer. Your work is still in this browser."];
  }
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
