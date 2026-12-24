import type { Analysis, Change, Decision, Search } from "./types";

export type Inputs = { traces: string | null; standards: string | null; changes: Change[] };

async function post<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
  const limit = AbortSignal.timeout(90_000);
  let r: Response;
  try {
    r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: signal ? AbortSignal.any([signal, limit]) : limit });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Error("The server did not answer. Your plan is kept in this browser. Try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new Error(data?.error ?? `The server answered ${r.status}. Try again.`);
  return data as T;
}

export const analyse = (i: Inputs, signal?: AbortSignal) => post<Analysis>("/api/analyse", i, signal);
export const search = (i: Inputs) => post<Search>("/api/search", i);
export const decide = (i: Inputs) => post<Decision>("/api/record", i);
export const starter = (traces: string) => post<{ standards: string }>("/api/starter", { traces });
export async function sampleStandards(): Promise<string> {
  const r = await fetch("/api/sample/standards");
  if (!r.ok) throw new Error("The sample standards could not be loaded. Try again.");
  return r.text();
}
