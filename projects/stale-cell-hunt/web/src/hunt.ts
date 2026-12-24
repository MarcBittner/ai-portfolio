import { Oracle } from "./oracle";
import { affected as precise } from "./recalc";
import { parseSchema, type Schema } from "./schema";
import { RuleError, Sheet, type Asked } from "./sheet";
import type { SqlJsStatic } from "sql.js";
import type { Case, Cell, Edit, Row, Rows, Rule, Step, Value } from "./types";

export type Failure = { kind: "stale" | "stopped"; edit: number; cell?: Cell; shown?: Value; right?: Value; message?: string };

export function same(a: Value, b: Value) {
  if (typeof a === "number" && typeof b === "number") return Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(a), Math.abs(b));
  return a === b;
}

function staleCells(schema: Schema, sheet: Sheet, right: Rows): Cell[] {
  const out: Cell[] = [];
  for (const { table, column } of schema.order) {
    for (const [id, row] of sheet.rows.get(table)!) {
      if (!same(row[column.name] ?? null, right[table]![id]![column.name] ?? null)) out.push({ table, column: column.name, row: id });
    }
  }
  return out;
}

/** Plays a case and stops at the first edit after which the sheet and SQLite disagree. */
export function play(schema: Schema, oracle: Oracle, rule: Rule, c: Case): Failure | null {
  const sheet = new Sheet(schema, c.rows);
  oracle.start(c.rows);
  for (const [i, edit] of c.edits.entries()) {
    try {
      sheet.apply(edit, rule);
    } catch (e) {
      if (e instanceof RuleError) return { kind: "stopped", edit: i, message: e.message };
      throw e;
    }
    const right = oracle.apply(edit);
    const cell = staleCells(schema, sheet, right)[0];
    if (cell) {
      const shown = sheet.value(cell.table, cell.row, cell.column);
      const value = right[cell.table]![cell.row]![cell.column] ?? null;
      // Everything this cell reads is right, so asking its formula again must give SQLite's answer.
      if (!same(sheet.answer(cell.table, cell.row, cell.column), value)) {
        throw new Error(`The formula engine and SQLite read ${cell.table}.${cell.column} differently.`);
      }
      return { kind: "stale", edit: i, cell, shown, right: value };
    }
  }
  return null;
}

export function dice(seed: number) {
  let a = seed >>> 0;
  const next = () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  return { chance: (p: number) => next() < p, upTo: (n: number) => Math.floor(next() * n), pick: <T>(list: readonly T[]) => list[Math.floor(next() * list.length)]! };
}
type Dice = ReturnType<typeof dice>;

const NAMES = ["Ada", "Birch", "Cove", "Dune", "Elm", "Fern"];
const KEYS = ["North", "South", "East"];
const NUMBERS = [0, 1, 2, 3, 4, 5, 10, 20, 50];

/** Makes the values a person could type. Text that a lookup matches on comes from a short list, so rows do meet. */
export function typist(schema: Schema, d: Dice) {
  const keys = new Set<string>();
  for (const t of schema.tables) {
    for (const c of t.columns) {
      for (const u of schema.uses(t.name, c.name)) {
        if (u.kind !== "lookup") continue;
        keys.add(`${t.name}.${u.match}`);
        keys.add(`${u.table}.${u.equals}`);
      }
    }
  }
  // Names do not repeat until all are used, so a person can tell the rows apart.
  let names: string[] = [];
  const name = () => {
    if (!names.length) names = [...NAMES];
    return names.splice(d.upTo(names.length), 1)[0]!;
  };
  const value = (table: string, column: string, type: string, rowsOf: (t: string) => number[], blank = 0.08): Value => {
    if (d.chance(blank)) return null;
    if (type === "number") return d.pick(NUMBERS);
    if (type === "text") return keys.has(`${table}.${column}`) ? d.pick(KEYS) : name();
    const rows = rowsOf(type.slice(1));
    return rows.length ? d.pick(rows) : null;
  };
  const row = (table: string, rowsOf: (t: string) => number[]): Row => {
    const out: Row = {};
    for (const c of schema.tables.find((t) => t.name === table)!.columns) if (!c.formula) out[c.name] = value(table, c.name, c.type, rowsOf);
    return out;
  };
  return { value, row };
}

/** What takes an edit back, worked out before the edit is made. */
function inverse(sheet: Sheet, edit: Edit): Edit {
  return edit.map((s): Step => {
    if (s.do === "add") return { do: "remove", table: s.table, row: s.row };
    if (s.do === "remove") return { do: "add", table: s.table, row: s.row, values: typed(sheet.schema, s.table, sheet.rows.get(s.table)!.get(s.row)!) };
    return { ...s, value: sheet.value(s.table, s.row, s.column) };
  }).reverse();
}

function typed(schema: Schema, table: string, row: Row): Row {
  return Object.fromEntries(schema.tables.find((t) => t.name === table)!.columns.filter((c) => !c.formula).map((c) => [c.name, row[c.name] ?? null]));
}

/** One random sheet and up to 20 edits: typing, clearing, pasting a row, adding, deleting and undo. */
export function randomCase(schema: Schema, seed: number): Case {
  const d = dice(seed);
  const type = typist(schema, d);
  const rows: Rows = {};
  for (const t of schema.tables) rows[t.name] = Object.fromEntries(Array.from({ length: 1 + d.upTo(4) }, (_, i) => [i + 1, {}]));
  const startRows = (t: string) => Object.keys(rows[t]!).map(Number);
  for (const t of schema.tables) for (const id of startRows(t.name)) rows[t.name]![id] = type.row(t.name, startRows);

  // The rows are followed with a rule that answers nothing: only typed values matter for choosing edits.
  const sheet = new Sheet(schema, rows);
  const rowsOf = (t: string) => [...sheet.rows.get(t)!.keys()];
  const next = new Map(schema.tables.map((t) => [t.name, startRows(t.name).length + 1]));
  const undo: Edit[] = [];
  const edits: Edit[] = [];
  const count = 3 + d.upTo(18);
  while (edits.length < count) {
    const table = d.pick(schema.tables);
    const ids = rowsOf(table.name);
    const columns = table.columns.filter((c) => !c.formula);
    const dice100 = d.upTo(100);
    let edit: Edit;
    if (dice100 < 12 && undo.length) {
      edit = undo.pop()!;
      edits.push(edit);
      sheet.apply(edit, () => []);
      continue;
    }
    if (dice100 < 28 || !ids.length) {
      const row = next.get(table.name)!;
      next.set(table.name, row + 1);
      edit = [{ do: "add", table: table.name, row, values: type.row(table.name, rowsOf) }];
    } else if (dice100 < 42) {
      edit = [{ do: "remove", table: table.name, row: d.pick(ids) }];
    } else if (dice100 < 55) {
      const row = d.pick(ids);
      const values = type.row(table.name, rowsOf);
      edit = columns.map((c) => ({ do: "set", table: table.name, row, column: c.name, value: values[c.name]! }));
    } else {
      const c = d.pick(columns);
      edit = [{ do: "set", table: table.name, row: d.pick(ids), column: c.name, value: type.value(table.name, c.name, c.type, rowsOf) }];
    }
    undo.push(inverse(sheet, edit));
    edits.push(edit);
    sheet.apply(edit, () => []);
  }
  return { rows, edits };
}

const rowCount = (c: Case) => Object.values(c.rows).reduce((n, t) => n + Object.keys(t).length, 0);
export const size = (c: Case) => ({ edits: c.edits.length, rows: rowCount(c) });

/** True when a reference points to a row that no part of the case ever creates. */
export function dangling(schema: Schema, c: Case) {
  const there = new Set(Object.entries(c.rows).flatMap(([t, rows]) => Object.keys(rows).map((id) => `${t}.${id}`)));
  for (const s of c.edits.flat()) if (s.do === "add") there.add(`${s.table}.${s.row}`);
  const lost = (table: string, column: string, value: Value) => {
    const type = schema.column(table, column)?.type ?? "";
    return value !== null && type.startsWith("→") && !there.has(`${type.slice(1)}.${value}`);
  };
  const lostIn = (table: string, row: Row) => Object.entries(row).some(([column, value]) => lost(table, column, value));
  return (
    Object.entries(c.rows).some(([t, rows]) => Object.values(rows).some((r) => lostIn(t, r))) ||
    c.edits.flat().some((s) => (s.do === "set" ? lost(s.table, s.column, s.value) : s.do === "add" && lostIn(s.table, s.values)))
  );
}

const UNSTEADY = "The rule gave two different answers for the same case. It may only depend on the change and the sheet, not on a counter, the clock or chance.";

/** Takes parts away for as long as the same kind of failure stays. The result fails, and no single part of it can go. */
export function shrink(schema: Schema, oracle: Oracle, rule: Rule, start: Case): { case: Case; failure: Failure } {
  let best = start;
  const first = play(schema, oracle, rule, start);
  if (!first) throw new Error(UNSTEADY);
  let failure = first;
  const attempt = (candidate: Case) => {
    if (dangling(schema, candidate)) return false;
    const f = play(schema, oracle, rule, candidate);
    if (f?.kind !== failure.kind) return false;
    best = { rows: candidate.rows, edits: candidate.edits.slice(0, f.edit + 1) };
    failure = f;
    return true;
  };
  attempt(start);
  const used = (table: string, column: string) => schema.uses(table, column).length > 0;

  for (let again = true; again; ) {
    again = false;
    for (let i = best.edits.length - 1; i >= 0; i--) {
      if (i >= best.edits.length) continue;
      if (attempt({ ...best, edits: best.edits.filter((_, k) => k !== i) })) again = true;
    }
    for (let i = best.edits.length - 1; i >= 0; i--) {
      for (let s = (best.edits[i]?.length ?? 0) - 1; s >= 0 && best.edits[i]!.length > 1; s--) {
        const edits = best.edits.map((e, k) => (k === i ? e.filter((_, x) => x !== s) : e));
        if (attempt({ ...best, edits })) again = true;
        if (!best.edits[i]) break;
      }
    }
    for (const [table, rows] of Object.entries(best.rows)) {
      for (const id of Object.keys(rows)) {
        const { [Number(id)]: _, ...rest } = best.rows[table]!;
        if (attempt({ ...best, rows: { ...best.rows, [table]: rest } })) again = true;
      }
    }
    for (const [table, rows] of Object.entries(best.rows)) {
      for (const [id, row] of Object.entries(rows)) {
        for (const [column, value] of Object.entries(row)) {
          if (value === null || !used(table, column)) continue;
          const now = best.rows[table]![Number(id)]!;
          if (attempt({ ...best, rows: { ...best.rows, [table]: { ...best.rows[table], [id]: { ...now, [column]: null } } } })) again = true;
        }
      }
    }
    for (let i = 0; i < best.edits.length; i++) {
      for (let s = 0; s < (best.edits[i]?.length ?? 0); s++) {
        const step = best.edits[i]![s]!;
        if (step.do !== "add") continue;
        for (const [column, value] of Object.entries(step.values)) {
          if (value === null || !used(step.table, column)) continue;
          const now = best.edits[i]![s] as typeof step;
          const slim = { ...now, values: { ...now.values, [column]: null } };
          if (attempt({ ...best, edits: best.edits.map((e, k) => (k === i ? e.map((x, y) => (y === s ? slim : x)) : e)) })) again = true;
        }
      }
    }
  }
  return { case: best, failure };
}

export type Frame = { rows: Rows; right: Rows; stale: Cell[]; changed: string[] };
export type Finding = {
  case: Case;
  failure: Failure;
  from: { edits: number; rows: number };
  sheet: number;
  frames: Frame[];
  asked: Asked[];
  sql: string;
};

const copy = (sheet: Sheet): Rows =>
  Object.fromEntries([...sheet.rows].map(([t, rows]) => [t, Object.fromEntries([...rows].sort(([a], [b]) => a - b).map(([id, r]) => [id, { ...r }]))]));

/** Plays the small case once more and keeps what a person needs to follow it. */
export function explain(schema: Schema, oracle: Oracle, rule: Rule, c: Case, failure: Failure): Pick<Finding, "frames" | "asked" | "sql"> {
  const sheet = new Sheet(schema, c.rows);
  oracle.start(c.rows);
  const start = oracle.apply([]);
  const frames: Frame[] = [{ rows: copy(sheet), right: start, stale: [], changed: [] }];
  let asked: Asked[] = [];
  c.edits.forEach((edit, i) => {
    let changed: string[] = [];
    try {
      const run = sheet.apply(edit, rule);
      changed = [...run.changed];
      if (i === failure.edit) asked = run.asked;
    } catch (e) {
      if (!(e instanceof RuleError)) throw e;
    }
    const right = oracle.apply(edit);
    frames.push({ rows: copy(sheet), right, stale: staleCells(schema, sheet, right), changed });
  });
  const { cell } = failure;
  if (cell && !frames.at(-1)!.stale.some((c) => c.table === cell.table && c.column === cell.column && c.row === cell.row)) throw new Error(UNSTEADY);
  return { frames, asked, sql: cell ? oracle.question(cell.table, cell.row, cell.column) : "" };
}

export type Cost = { edit: string; recalculated: number; needed: number };
export type Price = { rows: number; cells: number; edits: Cost[]; worst: Cost | null };

const BIG = 1000;
const extra = (e: { recalculated: number; needed: number }) => e.recalculated - e.needed;

/**
 * Makes one edit of each kind on a large sheet and counts the cells the rule had worked out again.
 * `needed` counts the cells that read a value the edit changed, whether or not their own value moved.
 */
export function price(schema: Schema, rule: Rule): Price {
  const d = dice(7);
  const type = typist(schema, d);
  const all = Array.from({ length: BIG }, (_, i) => i + 1);
  const rows: Rows = {};
  for (const t of schema.tables) rows[t.name] = Object.fromEntries(all.map((id) => [id, type.row(t.name, () => all)]));
  const sheet = new Sheet(schema, rows);
  const lean = new Sheet(schema, rows);
  const edits: Cost[] = [];
  // Some rows have nothing pointing at them, so each edit is made on five rows and the one that touches most is kept.
  // A try that recalculates too much goes first, so waste in one of the five is not hidden by the other four.
  const run = (edit: string, steps: (row: number) => Edit) => {
    const tries = [1, 2, 3, 4, 5].map((n) => {
      const edit = steps(n + 10 * edits.length);
      return { recalculated: sheet.apply(edit, rule).recalculated, needed: lean.apply(edit, precise).recalculated };
    });
    edits.push({ edit, ...tries.sort((x, y) => Number(extra(y) > 0) - Number(extra(x) > 0) || y.needed - x.needed)[0]! });
  };
  for (const t of schema.tables) {
    for (const c of t.columns.filter((x) => !x.formula)) {
      run(`Change ${t.name}.${c.name}`, (row) => {
        const before = sheet.value(t.name, row, c.name);
        let value = before;
        while (value === before) value = type.value(t.name, c.name, c.type, () => all, 0);
        return [{ do: "set", table: t.name, row, column: c.name, value }];
      });
    }
    run(`Add a row to ${t.name}`, (row) => [{ do: "add", table: t.name, row: BIG + row, values: type.row(t.name, () => all) }]);
    run(`Delete a row of ${t.name}`, (row) => [{ do: "remove", table: t.name, row }]);
  }
  const wasteful = edits.filter((e) => extra(e) > 0);
  const worst = wasteful.sort((a, b) => extra(b) - extra(a))[0] ?? null;
  return { rows: BIG, cells: schema.order.length * BIG, edits, worst };
}

export type Report =
  | { result: "found"; finding: Finding; keptPassed: number }
  | { result: "clean"; sheets: number; edits: number; keptPassed: number; price: Price };

export type Job = { schema: string; rule: Rule; seed: number; sheets: number; kept: Case[] };

export function hunt(sql: SqlJsStatic, job: Job, progress: (sheets: number, edits: number) => void = () => {}): Report {
  const schema = parseSchema(job.schema);
  const oracle = new Oracle(sql, schema);
  try {
    let edits = 0;
    const found = (c: Case, failure: Failure, sheet: number, keptPassed: number): Report => {
      const from = size(c);
      const small = shrink(schema, oracle, job.rule, { rows: c.rows, edits: c.edits.slice(0, failure.edit + 1) });
      return { result: "found", keptPassed, finding: { ...small, from, sheet, ...explain(schema, oracle, job.rule, small.case, small.failure) } };
    };
    for (const [i, c] of job.kept.entries()) {
      const failure = play(schema, oracle, job.rule, c);
      if (failure) return found(c, failure, 0, i);
    }
    for (let n = 1; n <= job.sheets; n++) {
      if (n % 10 === 1) progress(n - 1, edits);
      const c = randomCase(schema, job.seed * 100_003 + n);
      const failure = play(schema, oracle, job.rule, c);
      if (failure) return found(c, failure, n, job.kept.length);
      edits += c.edits.length;
    }
    progress(job.sheets, edits);
    return { result: "clean", sheets: job.sheets, edits, keptPassed: job.kept.length, price: price(schema, job.rule) };
  } finally {
    oracle.close();
  }
}
