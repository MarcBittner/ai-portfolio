export type Line = {
  name: string; kind: "segment" | "band"; seen: number; expected_now: number; expected_total: number;
  ratio: number | null; low: number; high: number; p: number; cases: number; filed_part: number;
};
export type Action = "hold" | "recalibrate" | "retrain" | "wait";
export type Verdict = { action: Action; why: string; until: string | null; segments: string[] };
export type Model = {
  id: string; name: string; team: string; cases: string; outcomes: string; window: number; segment_by: string;
  check: string; check_cost: number; miss_cost: number; plain: { ratio: number; alarm: boolean };
  corrected: number; verdict: Verdict;
};
export type Week = {
  end: string; cases: number; predicted: number; seen: number; filed_part: number; estimate: number | null;
  review: boolean;
};
export type Review = {
  as_of: string; window_start: string; window_end: string; plain: { ratio: number; alarm: boolean };
  overall: Line; groups: Line[]; finished_only: boolean; shift: number; share: number[]; weeks: Week[];
  speed: {
    z: number; changed: boolean; by_day: number; half_day: number;
    before: { outcomes: number; early: number }; recent: { outcomes: number; early: number };
  };
  verdict: Verdict; notes: string[]; features: string[]; tolerance: number; filing_window: number;
};
export type Candidate = {
  id: string; name: string; loss_plain: number; loss_corrected: number; fails: string[]; gain_z: number;
  groups: { name: string; ratio: number | null; low: number; high: number }[];
};
export type Comparison = { rows: Candidate[]; pick: string | null; note: string; folds: number };
export type Settled = {
  check_above: number; start: string; end: string; final_on: string; cases: number; actual: number;
  rows: {
    id: string; name: string; predicted: number; checked: number; missed: number; cost: number;
    segments: { name: string; predicted: number; actual: number }[];
  }[];
};
export type Ask = {
  model?: string; csv?: string; as_of?: string; window_end?: string; weeks: number; tolerance: number;
  window: number; check_cost: number; miss_cost: number;
};

export async function call<T>(path: string, ask?: Ask): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api/${path}`, ask && {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(ask),
    });
  } catch {
    throw new Error("The desk did not answer. Check your connection and press the button again.");
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new Error(body?.detail ?? `The desk answered with error ${res.status}. Press the button again.`);
  return body as T;
}
