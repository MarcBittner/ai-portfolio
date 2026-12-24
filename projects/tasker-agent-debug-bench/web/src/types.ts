export type StepId = "read" | "date" | "route" | "plan" | "gate";
export type Verdict = "ok" | "fed" | "broken" | "luck";
export type Change = "same" | "fixed" | "still_wrong" | "caused" | "uncovered";
export type ReaderKind = "rules" | "model";

export interface Office { code: string; names: string[]; cui: boolean }
export interface Build { version: string; settings: Record<string, string>; offices: Office[] }
export interface ReadAnswer { suspense: string | null; lead: string | null; coords: string[]; marking: string }
export interface Answers {
  read: ReadAnswer;
  date: { due: string | null };
  route: { lead: string | null; coords: (string | null)[] };
  plan: { internal: string | null };
  gate: { decision: "hold" | "release"; reasons: string[] };
}
export interface Memo { id: string; title: string; dated: string; memo: string }
export interface Case extends Memo { expected: Answers }

export interface StepResult<S extends StepId = StepId> {
  said: Answers[S]; given_right_input: Answers[S]; right: Answers[S]; verdict: Verdict;
}
export interface Result {
  status: "right" | "wrong" | "luck";
  steps: { [S in StepId]: StepResult<S> };
  broken: StepId[]; faults: StepId[]; shows_in: StepId | null;
}
export interface Compared { change: Change; because: StepId[]; new_faults: StepId[] }
export interface Reads { model: number; rules: number; why: Record<string, string> }
export interface Check { rule: string; ok: boolean; text: string; detail: string }
export interface BuildChange { step: StepId; what: string; from: string; to: string }
export interface RunResult {
  base: Record<string, Result>; draft: Record<string, Result>; compare: Record<string, Compared>;
  changes: BuildChange[]; gate: { checks: Check[]; open: boolean }; reads: Reads | null; prompt: string;
}
export interface Repair {
  step: StepId; key: string; value: string | null; label: string; build: Build;
  counts: { fixed: number; caused: number; uncovered: number }; hurts: string[]; in_draft: boolean;
}
export interface Released { build: Build; changelog: string; design: string; digest: string }
export interface Setting { key: string; step: StepId; name: string; options: { value: string; label: string; prompt?: string }[] }
export interface Sample {
  build: Build; cases: Case[]; settings: Setting[]; steps: { id: StepId; name: string }[];
  reasons: Record<string, string>; model_connected: boolean;
}
