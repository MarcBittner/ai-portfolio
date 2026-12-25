export type Range = { value: number; low: number; high: number };
export type Verdict = { answer: "test" | "stop" | "wait"; days_needed: number | null };
export type Slice = { name: string; rows: number; found_now: number | null; found: number | null; saves_now: number; saves: number };
export type Run = {
  key: string; name: string; title: string; first_loss: number; last_loss: number; epochs: number;
  logged: Range; corrected: Range; lift: Range; verdict: Verdict;
  swapped: number; fresh_slots: number; saves: number; taken_out: number; put_in: number; slices: Slice[];
};
export type Review = {
  runs: Run[]; pick: string | null; rivals: { key: string; name: string; gap: Range }[];
  production: { logged: Range; corrected: Range; saves: number };
  log: { days: number; rows: number; sessions: number; even_rows: number; even_weight: number; effective: number; largest: number };
};
export type Info = {
  people: number; posts: number; slots: number; explore: number; log_days: number; train_days: number;
  train_saves: number; torch: string; coverage: { logs: number; readings: number; held: number };
};
export type Trial = {
  people: number; needed: number; smallest: number; days: number; control: number; variant: number; lift: Range; endless: number; seed: number;
};
export type Own = {
  logged: Range; corrected: Range; lift: Range; now: { logged: Range; corrected: Range }; verdict: Verdict;
  slices: { name: string; rows: number; lift: Range | null }[]; slices_left_out: number;
  log: { rows: number; people: number; effective: number; largest: number; top_share: number };
};
export type Settings = { beside: boolean; depth: number; days: number; smallest: number; harm: number; cap: number | null };

const PATIENCE = 30_000;

export async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let r: Response;
  const limit = AbortSignal.timeout(PATIENCE);
  const both = signal ? AbortSignal.any([signal, limit]) : limit;
  try {
    r = await fetch(path, body
      ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: both }
      : { signal: both });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Error("The server does not answer. Try again in a few seconds.");
  }
  if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail ?? `The server answered with error ${r.status}. Try again.`);
  try { return await r.json() as T; } catch { throw new Error("The answer of the server could not be read. Try again."); }
}
