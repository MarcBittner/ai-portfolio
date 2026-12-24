export type Value = number | string | null;
export type Row = Record<string, Value>;
export type Cell = { table: string; column: string; row: number };

/** What the sheet tells the rule. A new or removed row comes as one change with all its values. */
export type Change =
  | { kind: "cell"; table: string; row: number; column: string; before: Value; after: Value }
  | { kind: "row added"; table: string; row: number }
  | { kind: "row removed"; table: string; row: number; values: Row };

/** One place where a formula reads a column. `table` and `column` name the cell that holds the formula. */
export type Use =
  | { kind: "same row"; table: string; column: string }
  | { kind: "reference"; table: string; column: string; through: string }
  | { kind: "lookup"; table: string; column: string; match: string; equals: string };

export interface Doc {
  columns(table: string): string[];
  uses(table: string, column: string): Use[];
  value(table: string, row: number, column: string): Value;
  rowsWhere(table: string, column: string, value: Value): number[];
  allRows(table: string): number[];
}

export type Rule = (change: Change, doc: Doc) => Cell[];

export type Step =
  | { do: "set"; table: string; row: number; column: string; value: Value }
  | { do: "add"; table: string; row: number; values: Row }
  | { do: "remove"; table: string; row: number };

/** One action of a person. A paste has several steps, and the sheet recalculates once at the end. */
export type Edit = Step[];

export type Rows = Record<string, Record<number, Row>>;
export type Case = { rows: Rows; edits: Edit[] };
