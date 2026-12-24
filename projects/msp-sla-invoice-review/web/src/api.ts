import type { Problem, Result, Work } from "./types";

export class Refused extends Error {
  constructor(public problems: Problem[], public more: number) { super("refused"); }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const stop = new AbortController();
  init?.signal?.addEventListener("abort", () => stop.abort());
  const timer = setTimeout(() => stop.abort(), 30_000);
  const r = await fetch(path, { ...init, signal: stop.signal });
  const body = await r.json().catch(() => null).finally(() => clearTimeout(timer));
  if (r.ok && body) return body as T;
  if (body?.errors) throw new Refused(body.errors, body.more ?? 0);
  throw new Error(`The server answered ${r.status}`);
}

export const getSample = () => call<Omit<Work, "rulings">>("/api/sample");
export const review = (work: Work, signal: AbortSignal) => call<Result>("/api/review", {
  method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(work), signal,
});
