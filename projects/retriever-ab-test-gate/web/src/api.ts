export type Range = { value: number; low: number; high: number };
export type Verdict = { answer: "test" | "stop" | "wait"; days_needed: number | null };
export type Slice = { name: string; rows: number; found_now: number | null; found: number | null; saves_now: number; saves: number };
export type Run = {
  key: string; name: string; title: string; first_loss: number; last_loss: number; epochs: number;
  logged: Range; corrected: Range; lift: Range; verdict: Verdict;
  swapped: number; saves: number; taken_out: number; put_in: number; slices: Slice[];
};
export type Review = {
  runs: Run[]; pick: string | null;
  production: { logged: Range; corrected: Range; saves: number };
  log: { days: number; rows: number; sessions: number; even_rows: number; even_weight: number; effective: number; largest: number };
};
export type Info = {
  people: number; pins: number; slots: number; explore: number; log_days: number; train_days: number;
  train_saves: number; torch: string; coverage: { logs: number; readings: number; held: number };
};
export type Trial = {
  people: number; days: number; control: number; variant: number; lift: Range; endless: number; seed: number;
};
export type Own = {
  logged: Range; corrected: Range; lift: Range; now: { logged: Range; corrected: Range }; verdict: Verdict;
  slices: { name: string; rows: number; lift: Range | null }[];
  log: { rows: number; people: number; effective: number; largest: number; top_share: number };
};
export type Settings = { beside: boolean; depth: number; days: number; smallest: number; harm: number; cap: number | null };

export async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body
      ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal }
      : { signal });
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new Error("The server does not answer. Try again in a few seconds.");
  }
  if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail ?? `The server answered with error ${r.status}. Try again.`);
  return r.json() as Promise<T>;
}
