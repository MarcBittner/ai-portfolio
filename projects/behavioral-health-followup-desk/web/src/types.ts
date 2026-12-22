export type Note = { id: number; title: string; body: string; nextVisit: string; patient: { name: string; caregiver?: string } };
export type Step = { name: string; detail: string; state: "ok" | "warn" | "stop" | "wait" };
export type Run = {
  status: "needs approval" | "escalated" | "approved";
  steps: Step[]; sent: string; replaced: { token: string; value: string }[];
  draft: string; source: string; rejectedDraft?: string; checks: { name: string; ok: boolean }[];
  tasks: string[]; costUsd: number; approvedBy?: string; finalText?: string;
};
export type Metrics = { leaked: number; crisisCaught: number; crisisTotal: number; falsePages: number; failures: string[] };
export type Verdict = { current: Metrics; candidate: Metrics; cases: number; blocked: boolean; reasons: string[] };
export type State = {
  notes: Note[]; runs: Record<string, Run>; version: number; cap: number; spent: number;
  proposals: { id: string; title: string; summary: string; diff: string }[];
  audit: { actor: string; action: string; noteId: number | null }[];
  vendors: { name: string; baa: boolean; gets: string }[];
};
