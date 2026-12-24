import type { Catalog } from "./policy.ts";

/** One SQL statement as the PostgreSQL grammar sees it. */
export type Node = { [key: string]: unknown };
export interface SqlParser {
  /** Throws on a syntax error. Returns one entry per statement. */
  parse(sql: string): Node[];
  print(statement: Node): string;
}

export type Caller = { id: string; name: string; platformId: number; merchantIds: number[] | null; twin: string };

export type Rows = { columns: string[]; rows: (string | null)[][]; more: boolean };
export type DbFailure = { code: string };
export type Lane = Rows | DbFailure;
export const failed = (lane: Lane): lane is DbFailure => "code" in lane;

export type Statement = { sql: string; params: (string | number | number[])[] };
export type ProofStatements = { fenced: Statement; twin: Statement; written?: { all: Statement; unlimited: Statement } };
export type ProofLanes = { fenced: Lane; twin: Lane; written?: { all: Lane; twin: Lane } };

export interface Database {
  catalog(): Promise<Catalog>;
  /** Planner estimate, without running anything. */
  cost(s: Statement): Promise<number | DbFailure>;
  /** Runs as the agent's own role: read only, column grants, row security, time and row limits. */
  answer(s: Statement, caller: Caller, maxRows: number): Promise<Lane>;
  /** Runs the comparison queries on one snapshot, as a role without row security. */
  proof(s: ProofStatements, caller: Caller, maxCost: number): Promise<ProofLanes>;
  /** Real names, emails and phone numbers, used to search answers for clear text. */
  knownPersonalData(): Promise<Map<string, string[]>>;
  reset(): Promise<void>;
}

export class BackendUnavailable extends Error {}

export type Draft = { sql: string; by: string };
export interface Model {
  draft(schema: string, question: string, refusal: { sql: string; reason: string } | null, visitor: string): Promise<Draft>;
}
