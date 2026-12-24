export type Check = { id: string; kind: "goal" | "guard"; weight: number; sql: string };
export type Ruling = "pass" | "fail";
export type Rulings = Record<string, Ruling>;
export type Spec = { title: string; prompt: string; checks: Check[]; pass_at: number; [more: string]: unknown };
export type Opened = { name?: string; spec: Spec; recorded: string; yaml: string };

export type Verdict = "right" | "wrong_pass" | "wrong_fail" | "open" | "void";
export type Value = string | number | null;
export type Line = { where: string; start: Value; want: Value; got: Value; same: boolean };
export type Step = {
  tool: string; args: Record<string, Value>; result: string;
  status: "read" | "wrote" | "refused" | "environment";
};
export type Case = {
  id: string; kind: "run" | "probe"; label: string; agent: string | null; steps: Step[]; answer: string | null;
  reward: number; passed: boolean; results: Record<string, boolean>; truth: "pass" | "fail" | "open" | "void";
  basis: string; verdict: Verdict; ruled: boolean; lines: Line[];
};
export type Finding = {
  id: string; kind: string; title: string; detail: string; cases: string[]; checks: string[]; fixable: boolean;
};
export type Tally = { agent: string; runs: number; reported: number; valid: number; low: number; high: number };
export type Review = {
  decision: "hold" | "approve"; findings: Finding[]; cases: Case[]; agents: Tally[]; solve: Tally;
  reversal: { grader: string; checked: string } | null; verdicts: Partial<Record<Verdict, number>>;
  checks: Record<string, { unstated: string[]; error: string; reads: string[] }>;
};
export type Fix = {
  what: string | null; why: string; checks: Check[] | null; source: string; model_note: string;
  tried: { what: string; because: string }[];
  flips: { label: string; before: number; after: number }[];
  edits: { id: string; before: Check | null; after: Check | null }[];
};
export type Outcome = { action: "approve" | "send_back"; text: string; yaml: string };
