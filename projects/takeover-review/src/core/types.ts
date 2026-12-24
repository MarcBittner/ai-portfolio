export type Files = Record<string, string>;
export type Row = Record<string, string | null>;
export type Side = "A" | "B";
export type Actor = "anon" | "member";
export type Op = "read" | "change" | "add" | "delete";

export interface Options {
  /** Browsers reach the database directly, so policies matter. Undefined: decided from the app. */
  direct?: boolean;
  owner?: string;
  answers: Record<string, "shared" | "private">;
  sessionHelpers: string[];
  /** The reader's own INSERT for a table the tool cannot fill. */
  inserts: Record<string, string>;
  /** SQL that runs after the app's own migrations. */
  fix: string;
  /** Steps left out because they hung or crashed Postgres: step key to reason. */
  skip: Record<string, string>;
}

export interface Job { app: string; files: Files; options: Options }

/** What runs right now, so that a hang can be blamed on it. */
export interface Step { key: string; sql: string; file?: string; line?: number }

export interface Failure { file: string; line: number; sql: string; message: string; affects: string | null }
export interface Place { file: string; line: number; text: string }

/**
 * apart: refused, while Salon A can do the same to its own row. reached: a row of B came back or changed.
 * nobody: refused for B and for A. unchecked: not tried or not decidable. none: the attempt does not apply.
 */
export type State = "apart" | "reached" | "nobody" | "unchecked" | "shared" | "none";

export interface Cell {
  state: State;
  reason: string;
  /** What the superuser prepared in the same transaction before the attempt. */
  setup: string[];
  sql: string;
  role: string;
  user: string;
  rows: Row[];
  own: { seen: number; of: number } | null;
}

export interface ObjectResult {
  kind: "table" | "view" | "function";
  name: string;
  /** "anon.read", "member.change", ... */
  cells: Record<string, Cell>;
  ownerPath: string | null;
  asks: boolean;
  /** Set when no row could be invented: why, and an INSERT to start from. */
  unfilled: { reason: string; insert: string } | null;
}

export type Origin = "request" | "session" | "constant" | "unknown";
export interface TracedValue { expression: string; origin: Origin; from: string; used: string | null; type: string }

export interface QueryResult {
  id: string;
  file: string;
  line: number;
  text: string;
  state: "apart" | "reached" | "unchecked" | "unread";
  reason: string;
  sql: string;
  values: TracedValue[];
  rows: Row[];
}

export interface Finding {
  id: string;
  kind: ObjectResult["kind"] | "query";
  object: string;
  ways: string[];
  sees: string;
  cause: string;
  place: Place | null;
  sql: string;
  ranAs: string;
  row: Row;
  fix: { kind: "sql" | "code"; text: string; file?: string; replaces: string; lines: number } | null;
  needsDirect: boolean;
}

export interface OwnerChoice {
  table: string;
  label: string;
  reason: string;
  users: string;
  membership: string | null;
  candidates: { table: string; reason: string }[];
}

export interface Unreached {
  files: { file: string; lines: number; reason: string }[];
  exports: { file: string; name: string; line: number }[];
  packages: { name: string; reason: string }[];
  tables: { name: string; reason: string }[];
  lines: number;
}

export type StageName = "read code" | "load" | "owner" | "twins" | "try" | "queries";

export interface Result {
  app: string;
  files: number;
  lines: number;
  direct: boolean;
  options: Options;
  stages: { name: StageName; label: string; ms: number }[];
  migrations: string[];
  statements: number;
  failures: Failure[];
  owner: OwnerChoice | null;
  objects: ObjectResult[];
  queries: QueryResult[];
  findings: Finding[];
  unreached: Unreached;
  /** What the downloaded test needs to build the same two customers again. */
  seed: string[];
  /** Values that only Salon B's rows hold. */
  marks: string[];
  /** Statements that sign a visitor or a member of Salon A in. */
  signIn: Record<Actor, string[]>;
  counts: { tried: number; unchecked: number; reached: number };
  stopped: (Step & { stage: string; reason: string }) | null;
}
