export type Verdict = "refuse" | "confirm" | "pass";

export interface Row { block: string; count: number; action: string; why: string; used_by: string; can_renew: string; verdict: Verdict }
export interface Link {
  address: string; action: string; attribute?: string; from?: string; to?: string; text: string; plan_path: string; plan_line: number;
}
export interface Affected { sensor: string; customer: string; uses: string; can_renew: boolean; reason: string }
export interface Finding {
  address: string; block: string; type: string; label: string; action: string; verdict: Verdict; reason: string; bootstrap: boolean;
  sensors: Affected[]; proven: Affected[]; restarted: string[]; not_restarted: string[]; flows_into: string[]; chain: Link[];
}
export interface Report {
  verdict: Verdict; sentence: string; sensors: number; fleet_size: number; customers: number; terraform_version: string;
  changes: Row[]; findings: Finding[]; notes: string[]; steps: { title: string; text: string }[];
}

export type Phase = "starting" | "healthy" | "cut off" | "recovering" | "two keys" | "changed safely" | "resetting";

export interface Key { id: string; new: boolean; last_used_ago_ms: number | null }
export interface Sensor {
  name: string; customer: string; note?: string; sending: boolean; touched: boolean; says: string; gateway_says: string;
  spool_percent: number; delay_ms: number; keys: Key[]; uses_new: boolean; received: number; late: number; lost: number;
  missing: number; check_in_ms: number; can_wake: boolean; manual: boolean;
}
export interface LostRange {
  sensor: string; customer: string; stream: string; records: number; from: string; to: string; from_seq: number; to_seq: number;
}
export interface Gap {
  sensor: string; customer: string; state: "open" | "draining" | "late, complete" | "lost"; logs: string[]; from: string;
  closed_at?: string; late_records: number; lost_records: number; lost: LostRange[];
}
export interface Run {
  kind: "as written" | "two applies" | "tag only"; visitor: string; started_at: string; settled: boolean; sensors: number;
  first_reject_ms: number | null; first_alert_ms: number | null; alert_name: string; last_back_ms: number | null;
  gaps_late: number; gaps_lost: number; late_records: number; lost_records: number; lost: LostRange[]; returns: number[];
  peak: number; throttled: number; gateway_was_stopped: boolean; events: { at: string; text: string; bad?: boolean }[];
}
export interface Alert { name: string; sensor: string; customer: string; state: string; since: string; summary: string }
export interface Fleet {
  now: string; phase: Phase; lock: { holder: string; left_ms: number } | null;
  strip: { sending: number; total: number; delay_ms: number; gaps_open: number };
  services: { name: string; ok: boolean; detail: string; ms: number }[];
  alerts: Alert[]; sensors: Sensor[]; ledger: Gap[]; run: Run | null; last: Record<string, Run>;
  refusal: { sentence: string; sensors: { sensor: string; customer: string; reason: string }[] } | null;
  has_record: boolean; history: { at: string; value: number }[];
  processes: { name: string; mb: number; restarts: number; running: boolean }[];
  fleet_since: string; fleet_why: string; stopped_until?: string; codes_left: number;
  fips_enabled: boolean; fips_version: string; fresh: boolean; idle_ms: number;
}
export interface State { you: string; fleet: Fleet | null }
