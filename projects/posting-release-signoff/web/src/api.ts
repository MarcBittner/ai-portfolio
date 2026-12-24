export type Tally = { total: number; failed: number };
export type PlanId = "rolling" | "drain";
export type Requirement = Tally & { key: string; label: string };
export type Plan = {
  label: string; forward: Tally; back: Tally; cells: Record<string, Tally>; requirements: Requirement[];
  best: Record<string, string>; proof: string; examples: Record<string, Record<string, string>>;
};
export type Side = { entries: number | null; balance: string | null; announced: number | null };
export type TraceStep = {
  who: string; what: string; sql: string; kind: "step" | "fault" | "script" | "error"; uncommitted: boolean;
  state: { A: Side; B: Side };
};
export type Trace = { story: string; seen: Record<string, string>; steps: TraceStep[] };
export type Result = {
  title: string; total: number; failed: number; today: Tally;
  plans: Record<PlanId, Plan>; traces: Record<string, Trace>; advice: Record<string, string>;
};
export type Sample = { id: string; title: string; text: string };
export type Pause = { arrivals: number; capacity: number; minutes: number; limit: number };
export type PauseResult = { ok: boolean; waiting: number; clear_minutes: number | null; words: string };
export type Repair = {
  source: "model" | "rules" | "none"; label: string; text: string; summary: string; note: string;
  edits: { title: string; why: string }[]; diff: { kind: "add" | "del" | "same" | "gap"; text: string }[];
  result: Result | null;
};
export type SignOffRecord = { release: string; sha256: string; plan: string; decided_at: string; cases_run: number };

export class ApiError extends Error {
  constructor(message: string, public reasons: string[] = []) { super(message); }
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    const signal = AbortSignal.timeout(120_000);
    res = await fetch(path, body === undefined ? { signal }
      : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal });
  } catch {
    throw new ApiError("The server did not answer. Check the connection and try again.");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok || data === null) {
    const d = data?.detail;
    if (d && typeof d === "object") throw new ApiError(d.message, d.reasons);
    throw new ApiError(typeof d === "string" ? d : `The server answered ${res.status}. Try again.`);
  }
  return data as T;
}
