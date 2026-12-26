export type Decision = "fund" | "hold" | "merge" | "stop" | "none";
export type Resource = "security" | "data" | "ai" | "legal" | "funds";

export interface Ask {
  id: string; name: string; pillar: string; sponsor: string; owner: string;
  stage: "idea" | "pilot" | "live"; evidence: "measured" | "no_baseline" | "estimate";
  process: string; capability: string; saving_pct: number; adoption_pct: number; cash_pct: number;
  other_cash: number; cash_source: string; claimed: number; run_cost: number; cost: number;
  security: number; data: number; ai: number; legal: number;
  needs: string[]; must_do: string; exit_date: string | null;
}
export interface Process { name: string; hours: number; rate: number }
export interface Agenda {
  asks: Ask[]; processes: Process[];
  capacity: Record<Resource, number>;
  policy: { no_baseline: number; estimate: number; freed_time: number };
  force: string[]; out: string[];
}
export interface Recorded { inputs: Agenda; decisions: Record<string, Decision> }
export interface Desk { agenda: Agenda; recorded: Recorded | null; incident: number }

export interface Value {
  claimed: number; not_in_hours: number; hours: number; worth: number; no_lever: number; unproven: number;
  alone: number; twice: number; stands: number; run: number; cost: number; net: number;
}
export interface Row {
  id: string; name: string; value: Value; decision: Decision; why: string; next: string; merge_into?: string;
  if_forced: { loses: number; pushes_out: string[]; brings: string[] } | null;
  gets_in: { resource: Resource; extra: number }[];
}
export interface Room {
  resource: Resource; label: string; used: number; room: number; asked: number;
  next_extra: number | null; next_gain: number; next_in: string[]; next_out: string[];
}
export interface Short { resource: Resource; short: number }
export interface Plan {
  status: "ok" | "no_fit"; asks: Row[]; funded: string[]; resources: Room[];
  totals: { claimed: number; not_in_hours: number; no_lever: number; unproven: number; alone: number;
    not_funded: number; twice: number; stands_funded: number; net_funded: number; cost: number };
  by_claim: { funded: string[]; stuck: string[]; net: number; stands: number; claimed: number } | null;
  same_plan_for_estimate: [number, number] | null;
  override: { costs: number; pushed_out: string[]; came_in: string[] } | null;
  since: { causes: string[]; broken: string[]; added: string[]; overshoot: Short[];
    fewest: { broken: string[]; keep: string[]; costs: number } | null } | null;
  conflict?: string; shortages?: Short[]; let_go?: string[]; required?: string[];
}
export interface Brief {
  opening: string; opening_by: string; promises: string; by: "rules" | "model"; note: string;
  lines: { id: string; name: string; decision: Decision; text: string; next: string; by: string; rejected: string }[];
}
