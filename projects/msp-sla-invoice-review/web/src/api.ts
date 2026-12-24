import type { Problem, Result, Work } from "./types";

export class Refused extends Error {
  constructor(public problems: Problem[], public more: number) { super("refused"); }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, init);
  const body = await r.json().catch(() => null);
  if (r.ok && body) return body as T;
  if (body?.errors) throw new Refused(body.errors, body.more ?? 0);
  throw new Error(`The server answered ${r.status}`);
}

export const getSample = () => call<Omit<Work, "rulings">>("/api/sample");
export const review = (work: Work, signal: AbortSignal) => call<Result>("/api/review", {
  method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(work), signal,
});
