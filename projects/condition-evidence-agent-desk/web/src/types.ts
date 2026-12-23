export type Line = { id: string; day: string; source: string; text: string };
export type Proposal = { condition: string; name: string; code: string; why: string; evidence: Line[]; status: string };
export type Step = { n: number; tool: string; args: Record<string, unknown>; ok: boolean; note: string };
export type Run = {
  planner: string; note: string; ended: string; steps: Step[]; proposals: Proposal[];
  skipped: { name: string; why: string; evidence: Line[] }[];
  context: Line[]; context_chars: number; context_budget: number; ms: number;
};
export type Me = {
  user: { name: string; role: string }; practice: string;
  users: Record<string, { name: string; role: string; practice: string }>;
  patients: { id: string; name: string; age: number; visit: string; problems: string[] }[];
  tasks: { patient: string; task: string; by: string }[]; audit: string[];
  ingest: { documents: number; lines: number; lab_rows: number; duplicates_dropped: number };
};
export type Evals = {
  cases: { patient: string; tests: string; expected: string[]; got: string[]; passed: boolean; calls: number;
    context_chars: number }[];
  correct: number; wrong: number; missed: number; release: boolean;
};
