export type Call = "copied" | "public" | "before" | "thin" | "nothing";
export type Verdict = "stands" | "public" | "before" | "thin";
export interface CodeFile { name: string; text: string; dates: string }
export interface PublicFile extends CodeFile { kind: string; source: string; on: boolean }
export interface Cite { file: string; lines: [number, number] }
export interface Entry { id: string; what: string; ours: Cite; theirs: Cite; call: Call; reason: string }
export interface Matter {
  language: string; access: string; min_run: number; marks_needed: number; whose: "ours" | "other";
  ours: CodeFile[]; theirs: CodeFile[]; public: PublicFile[]; entries: Entry[];
}
export interface Mark { kind: string; title: string; items: string[]; ours: number[]; theirs: number[]; count?: string; weight: number }
export interface Place { file: string; lines: [number, number][]; whole: [number, number]; date: string }
export interface Passage {
  id: string; verdict: Verdict; text: string; question: string; answer: string; tokens: number; marks: Mark[]; weight: number;
  source: string | null; origin: string | null; near: string | null; public_share: number;
  ours: Place; theirs: Place; public_lines: [number, number][];
}
export interface Finding {
  id: string; status: "holds" | "narrow" | "remove" | "restore" | "overruled"; head: string; text: string;
  finding: Verdict | "nothing"; passage: string | null; also: string[]; wording: string[];
  fix: { call: Call; ours?: [number, number]; theirs?: [number, number] } | null; question?: string; answer?: string;
}
export interface Result {
  passages: Passage[]; entries: Finding[]; missing: string[]; shortened: boolean;
  totals: { accused: number; matched: number; public: number; before: number; thin: number; left: number };
  open: { calls: number; missing: number; words: number; wording: number };
}
