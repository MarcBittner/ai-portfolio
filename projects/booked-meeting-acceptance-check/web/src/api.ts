export type Verdict = "ready" | "callback" | "later" | "release" | "stop";
export interface Rule {
  industries: string[]; regions: string[]; min_employees: number; max_employees: number;
  need_pain: boolean; need_decider: boolean; need_timing: boolean; need_time: boolean;
  max_start_months: number; contract_lead_months: number; target: number;
}
export interface ModelFinding { kind: string; turn: number; quote: string }
export interface Call {
  id: string; company: string; contact: string; title: string; industry: string; region: string;
  employees: number | null; invited: string[]; call_date: string; meeting: string; transcript: string;
  rep_name: string; ai: ModelFinding[]; tries: Record<string, [string, string]>;
}
export interface Fact { key: string; label: string; status: string; text: string; quote: string; turn: number | null; asked: string | null; by: string }
export interface Ask { key: string; question: string; why: string }
export interface Turn { n: number; who: "rep" | "buyer"; name: string; text: string }
export interface Review {
  id: string; verdict: Verdict; reason: string; next_step: string; call_again: string | null; facts: Fact[]; ask: Ask[];
  crm_fixes: string[]; crm: Record<string, string>; note: string; turns: Turn[]; dropped: string[];
}
export interface Week { reviews: Review[]; booked: number; ready: number; savable: number; target: number }
export interface Reread { source: "AI" | "rules"; label: string; findings: ModelFinding[]; added: number; dropped: string[] }

export class ApiError extends Error {
  constructor(message: string, readonly speakers: string[] = []) { super(message); }
}

async function send<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, body === undefined ? {} : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError("The server did not answer. Your work is safe in this browser. Try again in a few seconds.");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok || !data) throw new ApiError(data?.detail ?? "Something went wrong on the server. Try again.", data?.speakers);
  return data as T;
}

export const api = {
  sample: () => send<{ calls: Call[]; rule: Rule; model: boolean }>("/api/sample"),
  week: (calls: Call[], rule: Rule) => send<Week>("/api/week", { calls, rule }),
  check: (call: Call, rule: Rule) => send<Review>("/api/check", { call, rule }),
  reread: (call: Call, rule: Rule) => send<Reread>("/api/reread", { call, rule }),
};
