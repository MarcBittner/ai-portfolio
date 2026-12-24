import { parseFormula, reads, type Node, type Type } from "./formula";
import type { Use } from "./types";

export type Column = { name: string; type: Type; source?: string; formula?: Node };
export type Table = { name: string; columns: Column[] };
export type Schema = {
  tables: Table[];
  /** Formula columns, each one after everything it reads. */
  order: { table: string; column: Column }[];
  column(table: string, name: string): Column | undefined;
  uses(table: string, name: string): Use[];
  refTable(table: string, ref: string): string;
};

const NAME = /^[A-Za-z][A-Za-z0-9_]{0,23}$/;
export const MAX_TEXT = 4000;

export class SchemaError extends Error {
  constructor(readonly line: number, message: string) {
    super(`Line ${line}: ${message}`);
  }
}

/** Reads the sheet's tables: a table name at the start of a line, its columns indented below it. */
export function parseSchema(text: string): Schema {
  if (text.length > MAX_TEXT) throw new Error(`The tables are too long. The limit is ${MAX_TEXT.toLocaleString("en-US")} characters.`);
  const tables: (Table & { line: number })[] = [];
  const lines = new Map<Column, number>();
  text.split(/\r?\n/).forEach((raw, index) => {
    const line = index + 1;
    if (!raw.trim()) return;
    if (!/^\s/.test(raw)) {
      const name = raw.trim();
      if (!NAME.test(name)) throw new SchemaError(line, `"${name.slice(0, 30)}" is not a table name. Columns need spaces in front.`);
      if (tables.some((t) => t.name.toLowerCase() === name.toLowerCase())) throw new SchemaError(line, `there are two tables named ${name}.`);
      if (tables.length === 6) throw new SchemaError(line, "a sheet can have 6 tables here.");
      tables.push({ name, columns: [], line });
      return;
    }
    const table = tables.at(-1);
    if (!table) throw new SchemaError(line, "a table name at the start of a line must come first.");
    const m = /^\s+(\S+)\s+(.+?)\s*$/.exec(raw);
    if (!m) throw new SchemaError(line, 'write a column name and then number, text, "-> Table" or "= formula".');
    const [, name, rest] = m as unknown as [string, string, string];
    if (!NAME.test(name) || name.toLowerCase() === "id") throw new SchemaError(line, `"${name.slice(0, 30)}" cannot be a column name.`);
    if (table.columns.some((c) => c.name.toLowerCase() === name.toLowerCase())) throw new SchemaError(line, `${table.name} has two columns named ${name}.`);
    if (table.columns.length === 10) throw new SchemaError(line, "a table can have 10 columns here.");
    let column: Column;
    if (rest === "number" || rest === "text") column = { name, type: rest };
    else if (/^->/.test(rest)) column = { name, type: `→${rest.slice(2).trim()}` };
    else if (rest.startsWith("=")) column = { name, type: "", source: rest.slice(1).trim() };
    else throw new SchemaError(line, `"${rest.slice(0, 30)}" is not number, text, "-> Table" or "= formula".`);
    lines.set(column, line);
    table.columns.push(column);
  });
  if (!tables.length) throw new Error("There is no table yet.");

  const find = (name: string) => tables.find((t) => t.name === name);
  for (const t of tables) {
    if (!t.columns.some((c) => c.source === undefined)) throw new SchemaError(t.line, `${t.name} has no column that a person can fill in.`);
    for (const c of t.columns) {
      if (c.type.startsWith("→") && !find(c.type.slice(1))) throw new SchemaError(lines.get(c)!, `there is no table named "${c.type.slice(1)}".`);
    }
  }

  const order: Schema["order"] = [];
  const uses = new Map<string, Use[]>();
  const open: Column[] = [];
  const refTable = (table: string, ref: string) => find(table)!.columns.find((c) => c.name === ref)!.type.slice(1);

  function settle(table: string, c: Column) {
    if (c.source === undefined || c.formula) return;
    if (open.includes(c)) {
      throw new SchemaError(lines.get(c)!, `${table}.${c.name} depends on itself.`);
    }
    open.push(c);
    const seen = (t: string, name: string): Type => {
      const target = find(t);
      if (!target) throw new SchemaError(lines.get(c)!, `there is no table named "${t}".`);
      if (name === "id") return `→${t}`;
      const col = target.columns.find((x) => x.name === name);
      if (!col) throw new SchemaError(lines.get(c)!, `${t} has no column named "${name}".`);
      settle(t, col);
      return col.type;
    };
    try {
      const { node, type } = parseFormula(c.source, table, { typeOf: seen });
      c.type = type;
      for (const r of reads(node, table, c.name, (ref) => refTable(table, ref))) {
        const key = `${r.from}.${r.name}`;
        const list = uses.get(key) ?? [];
        if (!list.some((u) => JSON.stringify(u) === JSON.stringify(r.use))) list.push(r.use);
        uses.set(key, list);
      }
      c.formula = node;
    } catch (e) {
      if (e instanceof SchemaError) throw e;
      throw new SchemaError(lines.get(c)!, (e as Error).message);
    }
    open.pop();
    order.push({ table, column: c });
  }
  for (const t of tables) for (const c of t.columns) settle(t.name, c);
  if (!order.length) throw new Error("There is no formula yet, so no cell can go stale.");

  return {
    tables: tables.map(({ name, columns }) => ({ name, columns })),
    order,
    column: (t, name) => find(t)?.columns.find((c) => c.name === name),
    uses: (t, name) => uses.get(`${t}.${name}`) ?? [],
    refTable,
  };
}
