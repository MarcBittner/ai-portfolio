import { evaluate } from "./formula";
import type { Schema } from "./schema";
import type { Cell, Change, Doc, Edit, Row, Rows, Rule, Value } from "./types";

/** The rule itself failed: it threw, or it answered with something that is not a list of formula cells. */
export class RuleError extends Error {}

export type Asked = { change: Change; answer: Cell[] };
export type Run = { asked: Asked[]; recalculated: number; changed: Set<string> };

/** A wrong answer of the rule, as far as it can be written down. */
function print(answer: unknown) {
  try {
    return (JSON.stringify(answer) ?? String(answer)).slice(0, 90);
  } catch {
    return "a value that cannot be printed";
  }
}

const key = (table: string, column: string) => `${table}.${column}`;

/** The sheet as an app keeps it: calculated values are stored, and an edit refreshes what the rule names. */
export class Sheet {
  readonly rows = new Map<string, Map<number, Row>>();
  private readonly index = new Map<string, Map<Value, Set<number>>>();
  private readonly place = new Map<string, number>();
  private readonly doc: Doc;

  constructor(readonly schema: Schema, start: Rows) {
    for (const t of schema.tables) {
      this.rows.set(t.name, new Map());
      for (const c of t.columns) this.index.set(key(t.name, c.name), new Map());
    }
    schema.order.forEach((o, i) => this.place.set(key(o.table, o.column.name), i));
    for (const t of schema.tables) {
      for (const [id, row] of Object.entries(start[t.name] ?? {})) this.insert(t.name, Number(id), row);
    }
    for (const { table, column } of schema.order) {
      for (const id of this.rows.get(table)!.keys()) this.put(table, id, column.name, this.answer(table, id, column.name));
    }
    this.doc = Object.freeze({
      columns: (table: string) => this.table(table).columns.map((c) => c.name),
      uses: (table: string, column: string) => {
        if (!schema.column(table, column)) throw new Error(`${table} has no column "${column}"`);
        return schema.uses(table, column).map((u) => ({ ...u }));
      },
      value: (table: string, row: number, column: string) => {
        this.check(table, column);
        return this.value(table, row, column);
      },
      rowsWhere: (table: string, column: string, value: Value) => {
        this.check(table, column);
        return [...this.rowsWhere(table, column, value)];
      },
      allRows: (table: string) => {
        this.table(table);
        return [...this.rows.get(table)!.keys()];
      },
    });
  }

  private table(name: string) {
    const t = this.schema.tables.find((x) => x.name === name);
    if (!t) throw new Error(`there is no table "${name}"`);
    return t;
  }

  private check(table: string, column: string) {
    this.table(table);
    if (column !== "id" && !this.schema.column(table, column)) throw new Error(`${table} has no column "${column}"`);
  }

  value(table: string, row: number, column: string): Value {
    const r = this.rows.get(table)?.get(row);
    if (!r) return null;
    return column === "id" ? row : (r[column] ?? null);
  }

  rowsWhere(table: string, column: string, value: Value): Iterable<number> {
    if (value === null || value === undefined) return [];
    if (column === "id") return this.rows.get(table)!.has(value as number) ? [value as number] : [];
    return this.index.get(key(table, column))!.get(value) ?? [];
  }

  private insert(table: string, id: number, values: Row) {
    this.rows.get(table)!.set(id, {});
    for (const c of this.table(table).columns) {
      if (c.formula === undefined) this.put(table, id, c.name, values[c.name] ?? null);
    }
  }

  private put(table: string, id: number, column: string, value: Value) {
    const row = this.rows.get(table)!.get(id)!;
    const index = this.index.get(key(table, column))!;
    const before = row[column] ?? null;
    if (before !== null) index.get(before)?.delete(id);
    row[column] = value;
    if (value !== null) {
      if (!index.has(value)) index.set(value, new Set());
      index.get(value)!.add(id);
    }
  }

  /** What a formula cell should hold now, given the values stored around it. */
  answer(table: string, id: number, column: string): Value {
    const c = this.schema.column(table, column)!;
    const v = evaluate(c.formula!, table, id, (ref) => this.schema.refTable(table, ref), this);
    return v === "" ? null : v;
  }

  apply(edit: Edit, rule: Rule): Run {
    const run: Run = { asked: [], recalculated: 0, changed: new Set() };
    const waiting: (Set<number> | undefined)[] = this.schema.order.map(() => undefined);
    const wait = (at: number, row: number) => (waiting[at] ??= new Set()).add(row);

    const ask = (change: Change) => {
      let answer: Cell[];
      try {
        answer = rule(change, this.doc);
      } catch (e) {
        throw new RuleError(`The rule stopped with "${e instanceof Error ? e.message : String(e)}".`);
      }
      if (!Array.isArray(answer)) throw new RuleError("The rule did not answer with a list of cells.");
      for (const cell of answer) {
        const at = this.place.get(key(cell?.table, cell?.column));
        if (at === undefined || typeof cell.row !== "number") {
          throw new RuleError(`The rule answered ${print(cell)}, which is not a formula cell.`);
        }
        if (this.rows.get(cell.table)!.has(cell.row)) wait(at, cell.row);
      }
      run.asked.push({ change, answer: answer.map(({ table, column, row }) => ({ table, column, row })) });
    };

    const changes: Change[] = [];
    for (const step of edit) {
      const { table, row } = step;
      const rows = this.rows.get(table)!;
      if (step.do === "add") {
        if (rows.has(row)) continue;
        this.insert(table, row, step.values);
        this.schema.order.forEach((o, at) => o.table === table && wait(at, row));
        changes.push({ kind: "row added", table, row });
      } else if (!rows.has(row)) {
        continue;
      } else if (step.do === "remove") {
        const values = { ...rows.get(row)! };
        for (const c of this.table(table).columns) this.put(table, row, c.name, null);
        rows.delete(row);
        changes.push({ kind: "row removed", table, row, values });
      } else {
        const before = this.value(table, row, step.column);
        if (before === step.value) continue;
        this.put(table, row, step.column, step.value);
        changes.push({ kind: "cell", table, row, column: step.column, before, after: step.value });
      }
    }
    changes.forEach(ask);

    for (let at = 0; at < waiting.length; ) {
      const row = waiting[at]?.values().next();
      if (!row || row.done) {
        at++;
        continue;
      }
      waiting[at]!.delete(row.value);
      const { table, column } = this.schema.order[at]!;
      const before = this.value(table, row.value, column.name);
      const after = this.answer(table, row.value, column.name);
      run.recalculated++;
      if (before === after) continue;
      this.put(table, row.value, column.name, after);
      run.changed.add(`${table}.${column.name}.${row.value}`);
      ask({ kind: "cell", table, row: row.value, column: column.name, before, after });
      // A rule may name a cell that was already done in this edit. It gets its turn again.
      const again = waiting.findIndex((w) => w !== undefined && w.size > 0);
      if (again >= 0 && again < at) at = again;
    }
    return run;
  }
}
