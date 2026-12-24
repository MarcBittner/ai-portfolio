export type Kind = "payoff" | "insurance" | "tax";
export type Status = "cleared" | "accepted" | "review" | "missing";
export type Stage = "Ready to fund" | "Needs review" | "Waiting on documents";
export interface Check { label: string; ok: boolean; detail: string; problem: string }
export interface Doc { id: number; body: string; read_by: string; accepted_note: string | null }
export interface Condition { kind: Kind; label: string; status: Status; checks: Check[]; document: Doc | null }
export interface DocketFile {
  id: string; homeowner: string; address: string; city: string; home_value: number; balance: number;
  investment: number; funding_date: string; stage: Stage; conditions: Condition[];
}
export interface Rules { payoff_buffer_days: number; insurance_days: number; max_cltv: number }
export interface Replacement { label: string; file_id: string; kind: Kind; body: string }
export interface Docket {
  files: DocketFile[]; rules: Rules; waiting_mail: number; replacements: Replacement[];
  events: { id: number; file_id: string | null; message: string }[];
  totals: { ready: number; review: number; waiting: number; auto: number; received: number };
}
export interface Change { file_id: string; homeowner: string; before: Stage; after: Stage; why: string[] }
