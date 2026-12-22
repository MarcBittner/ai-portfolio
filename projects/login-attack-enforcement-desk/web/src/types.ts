export type Mode = "monitor" | "challenge" | "block";

export interface Totals {
  taken_over: number; attacks: number; attacks_stopped: number;
  players: number; players_challenged: number; players_blocked: number;
  minutes: { players: number; stopped: number; through: number }[];
}
export interface Rule {
  id: string; name: string; detail: string; mode: Mode;
  attacks: number; players: number; player_rate: number;
}
export interface Finding {
  id: string; source: string; platform: string; bug_class: string; title: string; team: string;
  severity: string | null; status: string; due: string | null; days_late: number; paid: number; actions: string[];
}
export interface State {
  totals: Totals;
  rules: Rule[];
  limit: number;
  endpoints: { endpoint: string; attacks: number; passwords_hit: number; top_client: string; clients: number;
    without_attestation: number }[];
  log: { time: string; ip: string; client: string; endpoint: string; account: string; attestation: string;
    result: string }[];
  audit: string[];
  findings: Finding[];
  gate: { sources: Record<string, string>; missing: string[] };
}
export interface Note { text: string; source: string; checked: string }
