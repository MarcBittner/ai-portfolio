export type Option = { value: string; explains: number; extra: number };
export type Question = { id: string; kind: "rule" | "term" | "nurse"; text: string; owner: string; wait: number; calls: string[]; options: Option[] };
export type Call = {
  id: string; day: string; reason: string; age: number; patient: string; payer: string; note: string; booked: string; assistant: string[]; outcome: string;
};
export type Clinic = {
  clinic: string; decision: "Go" | "Hold"; total: number; booked: number; wrong: number; missed: number; to_staff: number; agrees: number; corrected: number;
  failed: ("nurse" | "wrong" | "staff" | "calls")[]; bound: number; questions: Question[]; needed: string[] | null; more_days: number;
  go_live: string | null; answer_by: string; planned_due: string; changes: string[]; calls: Call[];
  answered: { id: string; who: "staff" | "sheet"; note: string; calls: number }[];
};
export type Board = { clinics: Clinic[]; unused: string[] };
export type Answer = { who: "staff" | "sheet"; value?: string; sign_off?: string };
export type Limits = { min_calls: number; wrong_pct: number; staff_pct: number };
export type Settings = { today: string; go_live: string; holidays: string[]; limits: Limits };
export type Week = { rules: string; words: string; calls: string; phrases: string };
export type Sample = { week: Week; settings: Settings; board: Board; model: boolean };
export type Message = { text: string; written_by: string; note: string };
