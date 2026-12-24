export type Verdict =
  | "good" | "defect" | "weak" | "too_strict" | "no_test" | "unclear" | "script_error" | "not_in_build";
export interface Requirement { id: string; text: string }
export interface Test { id: string; requirement: string; title: string; script: string }
export interface Workspace { build: string; requirements: Requirement[]; tests: Test[] }
export interface Outcome {
  result: "pass" | "fail" | "error" | "not_in_build";
  line: number | null; message: string; asserts: number; log: [number, string][];
}
export interface System extends Outcome { name: string; detail: string; caught?: boolean }
export interface TestResult {
  id: string; requirement: string; title: string; verdict: Verdict; reason: string; evidence: string;
  conforming: System[]; broken: System[]; build: Outcome | null;
}
export interface Row { id: string; meaning: string; verdict: Verdict; reason: string; caught: number; tried: number }
export interface Result {
  build: string; requirements: Row[]; tests: TestResult[];
  summary: { tests: number; requirements: number; passing: number; good: number; defects: number };
}
export interface Build { id: string; note: string }
export interface Change { test: Test; removed: string[]; added: { steps: string[]; catches: string[] }[] }
export interface Report { title: string; markdown: string }
/** A result and the exact workspace it was made from. */
export interface Ran { ws: Workspace; result: Result }
