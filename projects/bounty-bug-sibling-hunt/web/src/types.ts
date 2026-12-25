export type Attack = { leaks: boolean; argument: string; value: string; evidence: string; owner_works: boolean; foreign: boolean };
export type Finding = { line: number; read: string; arguments: string[]; via: string[] };
export type Case = { source: string; changed: number[]; attack: Attack; findings: Finding[] };
export type Change = { id: string; group: "reads" | "follow" | "guard"; label: string; why: string };
export type Reason = { id: string; label: string; why: string };
export type Verdict = "missed" | "caught" | "check by hand" | "fixed" | "clean";
export type Tool = Case & { name: string; product: string; verdict: Verdict; needs: Reason[]; note: string };
export type Pull = Case & { number: number; tool: string; title: string; verdict: "not checked" | "blocked" | "can merge" };
export type State = {
  report: { tool: string; diff: string[]; attack: Attack };
  score: { known: number; caught: number; open: number };
  rule: { on: string[]; knows_report: boolean; changes: Change[] };
  widened: { source: "model" | "rules"; note: string; changes: Reason[] } | null;
  gate: boolean;
  tools: Tool[];
  pulls: Pull[];
};
