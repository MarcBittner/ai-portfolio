export type CheckKey = "dropped" | "copies" | "groups" | "price";
export type Checks = Record<CheckKey, boolean>;
export interface Settings {
  min_right: number; max_critical: number; max_seconds: number; wrong_cost: number; volume: number; upkeep: Record<string, number>;
}
export interface Bar { key: string; text: string; state: "met" | "open" | "missed"; need: string }
export interface Approach {
  name: string; empty: boolean; cases: number; runs: number; repeats: number; dropped: number; right: number; low: number; high: number;
  critical_cases: number; critical_high: number; seconds: number | null; run_cost: number; mistake_cost: number; total: number; upkeep: number;
  always: number | null; bars: Bar[]; causes: { cause: string; runs: number; month: number }[];
}
export interface Other {
  name: string; kind: string; why: string; diff?: number; half?: number | null; proven?: boolean; points?: number; points_half?: number | null;
  more_groups?: number | null; month?: number;
}
export interface Copy { case: string; of: string; likeness: number; text: string; of_text: string }
export interface Result {
  headline: string; approaches: Approach[]; raw: Record<string, number>; raw_best: { name: string; right: number } | null;
  advice: { pick: string | null; status: "score" | "build" | "pilot" | "none"; open: Bar[]; others: Other[]; clean_cases_needed: number | null; level: number | null };
  evidence: {
    dropped: { by: Record<string, number>; examples: { approach: string; case: string; run: string; seconds: number | null; trace: string }[] };
    copies: Copy[]; texts: number; groups: { runs: number; cases: number; groups: number; largest: [string, number] };
  };
}
export interface Note { decision: string; text: string; by: "model" | "rules"; why: string; checks: { rule: string; ok: boolean; fault: string }[] }
export interface Ask { runs: string | null; cases: string; settings: Settings; checks: Checks; fix: [string, string] | null }
export interface Sample { runs: string; cases: string; settings: Settings }

export async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal } : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Error("The server did not answer. Check the connection and try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Error(data?.detail ?? "The server gave no usable answer. Try again in a moment.");
  return data as T;
}
