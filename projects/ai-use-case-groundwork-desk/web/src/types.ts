export type Use = "report" | "run" | "train" | "hosted";
export type Status = "allowed" | "approval" | "not_mentioned" | "prohibited";
export type Choice = "auto" | "pin" | "out";
export interface Answer { status: Status; weeks: number; clause: string; reason?: string; check?: string }
export type Answers = Partial<Record<Use, Answer>>;
export interface Agreement { id: string; name: string; text: string; unread: boolean; answers: Answers }
export interface Ask {
  id: string; name: string; sponsor: string; monthly_value: number; contract_value: number; needed_by: number | null;
  groundwork: string[]; data: { agreement: string; use: Use }[]; care_decision: boolean; choice: Choice;
}
export interface Workbook {
  team: { role: string; people: number; weekly_cost: number }[];
  groundwork: { id: string; name: string; in_progress: boolean; keep: boolean }[];
  requests: Ask[]; agreements: Agreement[];
  settings: { horizon: number; overrun_percent: number; amendment_weeks: number; cautious: boolean };
}
export type Verdict = "promise" | "displaced" | "blocked" | "too_late" | "too_big" | "no_people" | "out";
export interface Row {
  id: string; verdict: Verdict; finish: number | null; late_finish: number | null; earliest: number; deadline: number;
  firm: boolean; cost: number | null; why: string; drops: string[]; slips: { id: string; weeks: number }[];
  jobs: { key: string; name: string; role: string | null; weeks: number }[];
}
export interface Slot {
  key: string; name: string; role: string | null; person: number; start: number; end: number;
  kind: "groundwork" | "wait" | "build" | "review"; for: string[]; kept: boolean;
}
export interface Running {
  id: string; name: string; role: string; weeks: number; keep: boolean; needed: boolean; cost: number;
  drops: string[]; slips: { id: string; weeks: number }[];
}
export interface Lever { key: string; name: string; gain: number; spend: number; net: number; adds: string[]; drops: string[] }
export interface Plan {
  value: number; advice_value: number; pin_conflict: string; requests: Row[]; schedule: Slot[]; in_progress: Running[];
  levers: Lever[]; baseline: { finished: string[]; value: number; first: string[] };
  load: { role: string; used: number; available: number }[]; complete: boolean; note: string;
}
export interface Reading { answers: Record<Use, Answer>; source: "rules" | "model"; label: string; note: string }
