export class Refused extends Error {
  constructor(public errors: string[]) { super(errors.join(" ")); }
}

const visitor = Math.random().toString(36).slice(2);

export async function ask<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, body === undefined ? {} : {
      method: "POST", headers: { "content-type": "application/json", "x-visitor-id": visitor }, body: JSON.stringify(body),
    });
  } catch {
    throw new Refused(["The server cannot be reached. Your plan is safe in this browser. Try again in a moment."]);
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Refused(data?.errors ?? ["The server did not answer. Try again in a moment."]);
  return data as T;
}
