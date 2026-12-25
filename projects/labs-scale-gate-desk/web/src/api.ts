export type Hub = "West" | "East";
export type Skill = "eng" | "plat" | "qual";
export type People = Record<Skill, number>;
export type Call = "auto" | "now" | "stop";

export interface Evidence {
  owner_signed: boolean | null;
  active_users: number | null;
  target_users: number | null;
  before: number | null;
  after: number | null;
  cases: number | null;
  on_gateway: boolean | null;
}

export interface Bet {
  id: string;
  name: string;
  process: string;
  asks: "continue" | "transfer" | "scale";
  hub: Hub;
  data: "any" | Hub;
  benefit_k: number;
  metric: string;
  build: People;
  months: number;
  needs: string[];
  evidence: Evidence;
  update: string;
  call: Call;
}

export interface Rules {
  transfer_use_pct: number;
  scale_use_pct: number;
  min_cases: number;
  max_cost_pct: number;
  odds_pct: number;
}

export interface Portfolio {
  bets: Bet[];
  services: { id: string; name: string; live: boolean }[];
  teams: Record<Hub, { have: People; running: People }>;
  rules: Rules;
  hire_month: number;
}

export interface Place {
  state: "now" | "later" | "trial" | "parked" | "stopped";
  hub: Hub | null;
  start: number | null;
  build_from: number | null;
  live: number | null;
  value_k: number;
}

export interface Row extends Place {
  id: string;
  verdict: "stop" | "continue" | "transfer" | "scale";
  counted: number;
  gate: { why: string; checks: { key: string; ok: boolean; says: string }[] };
  why: string;
  own_copies: string[];
}

export interface Plan {
  rows: Row[];
  services: { id: string; hub: Hub; start: number; live: number }[];
  pools: { hub: Hub; skill: Skill; free: number; used: number[] }[];
  value_k: number;
  proven: boolean;
  even: { value_k: number; rows: { id: string; live: number | null; value_k: number }[]; asked: People; free: People };
  without_calls: { value_k: number; moved: { id: string; before: Place; after: Place }[] } | null;
}

export interface Hire {
  hub: Hub;
  skill: Skill;
  gain_k: number;
  proven: boolean;
}

export interface Reading {
  evidence: Partial<Evidence>;
  quotes: Record<string, string>;
  dropped: string[];
  source: "model" | "rules";
  note: string;
}

export class ApiError extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}

async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal } : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal,
    });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new ApiError(0, "The desk does not answer. Your work is still on this page. Try again in a moment.");
  }
  const answer = await r.json().catch(() => null);
  if (!r.ok || answer === null) {
    throw new ApiError(r.status, typeof answer?.detail === "string" ? answer.detail : "The desk could not answer. Try again in a moment.");
  }
  return answer as T;
}

export const api = {
  sample: () => call<Portfolio>("/api/sample"),
  plan: (p: Portfolio, s?: AbortSignal) => call<Plan>("/api/plan", p, s),
  hire: (portfolio: Portfolio, without_k: number, hub: Hub, skill: Skill, s?: AbortSignal) =>
    call<Hire>("/api/hire", { portfolio, without_k, hub, skill }, s),
  read: (text: string) => call<Reading>("/api/read", { text }),
  import: (csv: string, portfolio: Portfolio) => call<Portfolio>("/api/import", { csv, portfolio }),
  export: (p: Portfolio) => call<{ csv: string }>("/api/export", p),
};
