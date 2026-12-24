export interface Line { quantity: number; unitCents: number }

export interface Order {
  id: number;
  company: number;
  placedAt: string;
  discountBp: number;
  invoice: string | null;
  lines: Line[];
}

/** One small shop: who is signed in, how many orders a page shows, and what is in the database. */
export interface Case {
  viewer: number;
  pageSize: number;
  orders: Order[];
  /** Placed after the buyer has opened page 1. */
  late: Order | null;
}

export type Names = Record<number, string>;

export interface Settings {
  rounding: "line" | "order";
  maxStatements: number;
}

export interface Statement { sql: string; params: Record<string, unknown> | unknown[]; line: number | null }

export interface OrderNode { id: number; placedAt: string; totalCents: number; invoiceNumber: string | null }

export interface GraphQLError { message: string; extensions?: { debugMessage?: string } }

export interface Page { nodes: OrderNode[]; pageInfo: { endCursor: string | null; hasNextPage: boolean } }

export interface Exchange<Data> {
  variables: Record<string, unknown>;
  response: { data?: Data | null; errors?: GraphQLError[] };
  sql: Statement[];
}

/** What the change did when a buyer paged to the end and then opened every order by its number. */
export interface Trace {
  pages: Exchange<{ orders: Page }>[];
  byId: Exchange<{ order: OrderNode | null }>[];
  endless: boolean;
  deadEnd: boolean;
}

export type RuleId = "own" | "once" | "open" | "money" | "cost";

export interface Violation {
  rule: RuleId;
  kind: string;
  orderId: number | null;
  /** Page number from 1, or null when the order was opened by its number. */
  page: number | null;
  text: string;
}

export interface Stopped { message: string; file: string | null; line: number | null }

export class ChangeStopped extends Error {
  constructor(readonly stopped: Stopped) { super(stopped.message); }
}

export interface TestResult { name: string; pass: boolean; message: string | null }

export interface TestRun { tests: TestResult[]; tried: Case[] }

export interface Engine {
  runCases(code: string, cases: Case[]): Promise<Trace[]>;
  runTests(code: string, tests: string): Promise<TestRun>;
}
