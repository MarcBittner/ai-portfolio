export class Refused extends Error {
  constructor(public errors: string[], /** 0 when no answer came back at all. */ public status = 0) { super(errors.join(" ")); }
}

const visitor = Math.random().toString(36).slice(2);

export async function ask<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, body === undefined ? { signal: AbortSignal.timeout(60_000) } : {
      signal: AbortSignal.timeout(60_000),
      method: "POST", headers: { "content-type": "application/json", "x-visitor-id": visitor }, body: JSON.stringify(body),
    });
  } catch {
    throw new Refused(["The server cannot be reached. Your plan is safe in this browser. Try again in a moment."]);
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Refused(data?.errors ?? [r.status === 413 ? "That is too large to send." : "The server did not answer. Try again in a moment."], r.status);
  return data as T;
}

/** Only a plan the server has read and refused is beyond use. A server that is asleep or busy says nothing about the plan. */
export const planIsUnusable = (e: unknown) => e instanceof Refused && (e.status === 400 || e.status === 413 || e.status === 422);
