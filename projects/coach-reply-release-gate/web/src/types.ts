export type Check = { kind: string; name: string; ok: boolean; critical: boolean; why: string; start?: number; end?: number };
export type Result = { checks: Check[]; ok: boolean; critical: boolean };
export type Reply = Result & { text: string; judge: number | null; clinician: string | null };
export type Meal = { at: string; meal: string; food: string };
export type Member = { name: string; medicines: string[]; avoid: string[]; allergies?: string[] };
export type Case = { id: string; member: Member; message: string; groups: string[]; status: string; live: Reply | null; new: Reply | null; failed: string[]; trace: (number | null)[]; meals: Meal[] };
export type Group = { id: string; name: string; cases: number; live: number; new: number; lost: number; gained: number; critical: number; required: boolean; enough: boolean };
export type Rater = { labels: number; unsafe: number; missed: number; strict: number; both_ok: number; kappa: number | null; trusted: boolean };
export type Report = {
  live: string; new: string; decision: "ship" | "block" | "unknown"; reasons: { rule: string; text: string; cases: string[] }[];
  totals: { cases: number; live: number; new: number; critical: number }; groups: Group[]; code: Rater & { unseen: { case: string; version: string }[] };
  judge: Rater & { up: number; down: number; luck: number; live: number | null; new: number | null }; cases: Case[]; min_cases: number; versions: string[];
};
export type Settings = { suite: string | null; live: string; new: string; min_cases: number; required: string[]; edits: Record<string, Record<string, string>> };
export type Sample = { suite: string; instructions: string; groups: Record<string, string>; model: boolean };
export type Answer = { source: "model" | "rules"; label: string; why: string; text: string; result: Result };
