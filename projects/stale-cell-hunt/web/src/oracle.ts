import type { Database, SqlJsStatic, Statement } from "sql.js";
import { toSql } from "./formula";
import type { Schema } from "./schema";
import type { Edit, Row, Rows, Value } from "./types";

const q = (name: string) => `"${name}"`;

/** The same tables in SQLite. After every edit it works out every formula again, so it has no rule to get wrong. */
export class Oracle {
  private readonly db: Database;
  private readonly ready = new Map<string, Statement>();
  private readonly updates: string[];

  constructor(sql: SqlJsStatic, private readonly schema: Schema) {
    this.db = new sql.Database();
    for (const t of schema.tables) {
      const cols = t.columns.map((c) => `${q(c.name)} ${c.type === "number" ? "REAL" : c.type === "text" ? "TEXT" : "INTEGER"}`);
      this.db.run(`CREATE TABLE ${q(t.name)} (id INTEGER PRIMARY KEY, ${cols.join(", ")})`);
    }
    this.updates = schema.order.map(({ table, column }) => `UPDATE ${q(table)} AS o SET ${q(column.name)} = ${this.expression(table, column.name)}`);
  }

  private expression(table: string, column: string) {
    const c = this.schema.column(table, column)!;
    const sql = toSql(c.formula!, (ref) => this.schema.refTable(table, ref));
    return c.type === "text" ? `NULLIF(${sql}, '')` : sql;
  }

  private run(sql: string, values: Value[] = []) {
    let s = this.ready.get(sql);
    if (!s) this.ready.set(sql, (s = this.db.prepare(sql)));
    s.run(values);
  }

  private insert(table: string, id: number, values: Row) {
    const cols = this.schema.tables.find((t) => t.name === table)!.columns.filter((c) => c.formula === undefined);
    this.run(
      `INSERT OR IGNORE INTO ${q(table)} (id, ${cols.map((c) => q(c.name)).join(", ")}) VALUES (?${", ?".repeat(cols.length)})`,
      [id, ...cols.map((c) => values[c.name] ?? null)],
    );
  }

  start(rows: Rows) {
    this.run("BEGIN");
    for (const t of this.schema.tables) {
      this.run(`DELETE FROM ${q(t.name)}`);
      for (const [id, row] of Object.entries(rows[t.name] ?? {})) this.insert(t.name, Number(id), row);
    }
    this.run("COMMIT");
  }

  /** Applies the edit with plain SQL and returns every row with every formula worked out from nothing. */
  apply(edit: Edit): Rows {
    this.run("BEGIN");
    for (const s of edit) {
      if (s.do === "add") this.insert(s.table, s.row, s.values);
      else if (s.do === "remove") this.run(`DELETE FROM ${q(s.table)} WHERE id = ?`, [s.row]);
      else this.run(`UPDATE ${q(s.table)} SET ${q(s.column)} = ? WHERE id = ?`, [s.value, s.row]);
    }
    for (const u of this.updates) this.run(u);
    this.run("COMMIT");
    const out: Rows = {};
    for (const t of this.schema.tables) {
      const sql = `SELECT * FROM ${q(t.name)} ORDER BY id`;
      let s = this.ready.get(sql);
      if (!s) this.ready.set(sql, (s = this.db.prepare(sql)));
      const rows: Record<number, Row> = {};
      while (s.step()) {
        const { id, ...rest } = s.getAsObject() as Row;
        rows[id as number] = rest;
      }
      s.reset();
      out[t.name] = rows;
    }
    return out;
  }

  /** The question a person can put to the database to see the right value of one cell. */
  question(table: string, row: number, column: string) {
    return `SELECT ${this.expression(table, column)}\nFROM ${q(table)} o WHERE o.id = ${row};`;
  }

  close() {
    for (const s of this.ready.values()) s.free();
    this.db.close();
  }
}
