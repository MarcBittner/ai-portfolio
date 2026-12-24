export type Files = Record<string, string>;

export type Kind = "comparison" | "boundary" | "boolean" | "arithmetic" | "constant" | "removed call" | "early return" | "state name" | "other";

export interface Change {
  file: string;
  /** Number of the switch inside its file. */
  n: number;
  kind: Kind;
  start: number;
  end: number;
  line: number;
  /** The nearest named function; for a top-level constant, the first function that uses it. */
  place: string;
  constant?: string;
  before: string;
  after: string;
  replacement: string;
  /** Survives moved lines: file, place, text and count, but no line number. */
  key: string;
}

export interface CompiledSource {
  file: string;
  code: string;
  changes: Change[];
  lines: number[];
  error?: string;
}

export interface Module {
  file: string;
  code: string;
  test: boolean;
}

export interface Program {
  modules: Module[];
  changes: Change[];
  lines: Record<string, number[]>;
  /** Measured files with a syntax error. A test may never load them, so they are named here. */
  broken: { file: string; error: string }[];
}

export interface Switch {
  file: string;
  n: number;
}

export interface TestId {
  file: string;
  name: string;
}

export const testKey = (test: TestId): string => `${test.file} > ${test.name}`;

export type Request =
  | { type: "load"; modules: Module[] }
  | { type: "list" }
  | { type: "learn"; test: TestId; clockShiftMs: number }
  | { type: "try"; tests: TestId[]; on: Switch | null };

export interface Listed {
  tests: TestId[];
  skipped: TestId[];
  broken: { file: string; error: string }[];
}

export interface Learned {
  error: string | null;
  ms: number;
  reached: string[];
  lines: Record<string, number[]>;
}

export interface Tried {
  results: { test: TestId; error: string | null; ms: number }[];
}

export type Reply = { type: "started" } | { type: "listed"; value: Listed } | { type: "learned"; value: Learned } | { type: "tried"; value: Tried };
