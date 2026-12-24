export class Refused extends Error {
  constructor(public errors: string[]) { super(errors.join(" ")); }
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined
      : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Refused(["The server did not answer. Your data is still here. Try again in a few seconds."]);
  }
  if (!r.ok) throw new Refused((await r.json().catch(() => null))?.errors ?? [`Request failed (${r.status}).`]);
  return r.json() as Promise<T>;
}
