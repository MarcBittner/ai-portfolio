export type Tool = {
  name: string; job: string; cost: number; seats: number; active: number; owner: string; path: string;
  renews_in: number; suggested: string; verdict: string; reason: string; cost_per_user: number;
};
export type Audit = {
  tools: Tool[];
  totals: { tools: number; annual_spend: number; annual_savings: number; tools_dropped: number; no_owner: number; decide_within_90_days: number };
};
export type Rules = {
  mql_score: number; sla_tier1: number; sla_tier2: number; sla_tier3: number;
  tier1_to_owner: boolean; partner_to_manager: boolean; skip_away_reps: boolean; escalate_missed: boolean;
};
export type Lead = { id: string; tier: number; source: string; score: number; owner: string; rule: string; hours: number; sla: number; met: boolean; sql: boolean };
export type Run = {
  leads: Lead[]; sop: string;
  summary: { leads: number; mql: number; sql: number; pipeline: number; within_sla_pct: number; missed_sla: number; median_hours: number; unassigned: number };
};
export type Answer = { text: string; source: string; checked: string };
