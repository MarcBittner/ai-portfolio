export type Sources = { ticket: string; before: string; after: string; tests: string };
export type Sample = Sources & { id: string; title: string };
export type Outcome = { kind: "returns" | "throws"; java: string };
export type Gap = {
  call: string;
  method: string;
  params: { name: string; value: string }[];
  code: Outcome;
  other: Outcome;
  imports: string[];
};
export type Version = {
  id: number;
  line: number;
  start: number;
  end: number;
  original: string;
  replacement: string;
  lineAfter: string;
  kind: string;
  result: "noticed" | "missed" | "unchecked";
  noticedBy: string | null;
  gap: Gap | null;
  tried: number;
};
export type TestResult = { name: string; passed: boolean; message: string | null; passedBefore: boolean | null };
export type Report = {
  verdict: "broken" | "red" | "gaps" | "unfinished" | "look" | "ready" | "empty";
  problem: { where: "code" | "tests"; line: number; message: string } | null;
  tests: TestResult[];
  oldCodeNote: string | null;
  changedLines: number[];
  codeLines: number[];
  runLines: number[];
  versions: Version[];
  leftOut: number;
  millis: number;
};
export type Reading = { source: "model" | "rules"; side: "code" | "other" | "unclear"; lines: string[]; why: string; note: string };
