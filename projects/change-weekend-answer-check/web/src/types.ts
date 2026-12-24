export type Change = {
  id: string; title: string; also: string[]; minutes: number; backout: number; can_do: string[];
  approved_by: string | null; after: string[]; takes_down: string[]; uses: string[];
  backup_ready: string | null; due: string | null; must: boolean;
};
export type Scenario = {
  title: string; brief: string; first_day: string;
  windows: { opens: string; closes: string }[];
  freezes: { system: string; starts: string; ends: string; reason: string }[];
  people: { name: string; on: string; off: string; also: string[] }[];
  changes: Change[];
};
export type Verdict = "Accept" | "Revise" | "Reject" | "Unclear" | "Brief broken";
export type Finding = {
  kind: "rule" | "fact" | "missing" | "scope"; rule: string | null; about: string; change: string | null;
  title: string | null; text: string; line: number | null; key: string; disputed: string;
};
export type Step = {
  change: string; title: string; deferred: boolean; read: boolean; owner: string | null; by_model: boolean;
  minutes: number; backout: number; start: number | null; start_text: string | null; end_text: string | null;
  back_text: string | null; line: number | null;
};
export type Times = {
  windows: [number, number][];
  freezes: { system: string; from: number; to: number; changes: string[] }[];
  due: Record<string, number>; backup: Record<string, number>;
};
export type Grade = {
  verdict: Verdict; headline: string; solvable: boolean; proven: boolean; findings: Finding[];
  writing: { name: string; ok: boolean; note: string }[]; steps: Step[]; lines: string[]; unread: string[]; times: Times;
};
export type Edit = { change: string; title: string; from: string; to: string };
export type Quote = { change: string; quote: string };
export type Answer = {
  id: number; name: string; about: string; text: string; disputes: Record<string, string>; quotes: Quote[];
  edits?: Edit[]; stated?: string[]; asideKept?: boolean; proven?: boolean; note?: string;
};
export type Sample = { scenario: Scenario; answers: { name: string; about: string; text: string }[] };
export type Fix = { label: string; path: (string | number)[]; from: string | number; to: string | number; minutes: number };
export type Trap = {
  rule: string; title: string; status: "catches" | "sometimes" | "never" | "absent" | "unknown";
  wrong: number; of: number; text: string; fix: Fix | null;
};
export type BriefTest = {
  solvable: boolean; proven: boolean; traps: Trap[]; deferred: string[][];
  conflict: { rules: string[]; changes: string[]; fixes: Fix[] } | null;
};
