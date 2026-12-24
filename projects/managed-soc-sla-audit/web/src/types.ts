export type Outcome = "contest" | "in_their_favour" | "cannot_prove" | "agreed_missed" | "agreed_met";
export type Span = { from: string; to: string };
export type Clock = { limit: number; minutes: number | null; met: boolean; paused: number; stopped_at: string | null };
export type LogEvent = {
  case: string; time: string; by: string; event: string; detail: string; reference: string; proof: string;
};
export type Notice = {
  provider_knew: string | null; we_knew: string | null; customer_by_provider: string | null;
  customer_by_us: string | null; outer_limit: string; passed: boolean;
};
export type Case = {
  id: string; alert_type: string; severity: string; outcome: Outcome; started_at: string | null; triage: Clock | null;
  escalate: Clock | null; incident: boolean; why: { clause: string | null; text: string }[]; rests_on: string[];
  if_confirmed: Outcome | null; if_confirmed_why: string | null; split: { provider: number; handoff: number; us: number } | null;
  contained_minutes: number | null; over_minutes: number; notice: Notice | null; pauses: Span[]; counted_pauses: Span[];
  reported: { triage: number | null; escalate: number | null; met: boolean }; asset: string; data: string;
  events: LogEvent[];
};
export type Level = {
  severity: string; cases: number; reported_percent: number; contract_percent: number; target_percent: number;
  credit_percent: number;
};
export type Option = { key: "stop" | "contain" | "take_back"; allowed: boolean; why: string; saves: number };
export type Advice = "take_back" | "contain" | "correct" | "stop" | "keep";
export type PlanRow = {
  alert_type: string; cases: number; incidents: number; missed: number; their_late: number; our_late: number;
  options: Option[]; advice: Advice; because: string; saves: number;
};
export type Reading = Record<string, string | boolean>;
export type Review = {
  totals: {
    cases: number; reported_met: number; contract_met: number; reported_percent: number; contract_percent: number;
    contest: number; in_their_favour: number; cannot_prove: number; agreed_missed: number; agreed_met: number;
    credit: number; credit_percent: number; credit_already_reported: number; currency: string; claim_by: string;
    for_legal: string[];
  };
  levels: Level[]; clauses: Record<string, string[]>; cases: Case[];
  plan: { types: PlanRow[]; hours_free: number; hours_used: number; hours_wanted: number; recovered: number };
  reading: Reading; contract_reading: Reading; month: string; service: string; time_zone: string;
  customer_notice_hours: number;
};
export type Settings = {
  hours_per_week: number; minutes_per_case: number; automation_percent: number; after_hours_cover: boolean;
  false_containments: number; noise_ceiling_percent: number;
};
export type Claim = LogEvent & { quote: string; found_by: "model" | "rules" };
export type Reply = { rows: Claim[]; dropped: string[]; source: string };
export type Letter = { text: string; source: string; note: string };
export type Sample = {
  contract: string; cases: string; events: string; reply: string; settings: Settings; model: boolean;
  vocabulary: { by: string; event: string; details: string[] }[];
};
export type State = {
  contract: string; cases: string; events: string; reply: string; clauses: Reading; settings: Settings;
  found: Reply | null;
};
