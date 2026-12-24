export type Label = "invented" | "faithful";
export type LineState = Label | "unread" | "clean" | "replaced";
export type Finding = { level: "invented" | "read"; kind: string; start: number; end: number; text: string; why: string };
export type OwnLine = { line: string; text: string; cents?: number; seconds?: number };
export type Row = {
  line: string; case: string; source: string; text: string; final: string; live_text: string; state: LineState;
  label: Label | null; flagged: boolean; findings: Finding[]; terms: string[];
};
export type Rule = { id: string; title: string; state: "pass" | "fail" | "skip"; value: string; need: string; action: string };
export type Score = { raw: number; honest: number; reachable: number; invented: number; unread: number; replaced: number };
export type TableRow = {
  run: string; guard: boolean; verdict: Verdict; blocked_by: string[]; raw: number; honest: number; invented: number;
  unread: number; replaced: number; figures: number; cents: number | null; seconds: number | null;
};
export type Words = { case: string; terms: string[]; live: string[]; raw: string[]; honest: string[]; reachable: string[] };
export type Verdict = "hold" | "ship" | "live";
export type Gate = {
  verdict: Verdict; summary: string; rules: Rule[]; candidate: Score & { rows: Row[] }; live: Score; table: TableRow[]; words: Words[];
  checker: { read: number; found: number; caught: number; taught: number; false_alarms: number;
    missed: { run: string; line: string; text: string; source: string }[] };
};
export type Run = { id: string; name: string; model: string; note: string; change: string; prompt: string };
export type Case = { id: string; group: string; from: string; to: string; resume: string; job: string; terms: string[] };
export type SuiteRun = Run & { input_tokens: number; output_tokens: number; price: { input: number; output: number } };
export type Suite = { runs: SuiteRun[]; cases: Case[]; sample_run: OwnLine[]; model: boolean };
export type State = {
  run: string; guard: boolean; live_run: string; live_guard: boolean; labels: Record<string, Label>; watch: string[];
  max_cents: number; max_seconds: number; min_caught: number; own: OwnLine[] | null;
};
export type Checked = {
  lines: { text: string; role: string }[]; terms: string[]; reachable: string[];
  result: null | { line: number; findings: Finding[]; said: string[]; honest: string[]; state: "invented" | "unread" | "clean" };
};
export type Tailored = {
  text: string; source: string; model: boolean; note: string; line: number;
  attempts: { text: string; findings: Finding[] }[];
};
export type Reading = {
  source: string; model: boolean; note: string; dropped: number;
  claims: { words: string; supported: boolean; quote: string; why: string }[];
};
