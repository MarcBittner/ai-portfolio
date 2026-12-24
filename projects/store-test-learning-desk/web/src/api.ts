export class Refused extends Error {
  constructor(public problems: string[]) { super(problems.join(" ")); }
}

export async function post<T>(path: string, body: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Refused(["The desk did not answer. Check the connection and press the button again."]);
  }
  const d = await r.json().catch(() => null);
  if (!r.ok || !d) throw new Refused(d?.problems ?? [`The desk could not do that (code ${r.status}). Try again.`]);
  return d as T;
}

export async function sample(): Promise<string> {
  try {
    const r = await fetch("/api/sample");
    if (!r.ok) throw new Error();
    return (await r.json()).csv;
  } catch {
    throw new Refused(["The sample could not be loaded. Press Reset sample data to try again."]);
  }
}
