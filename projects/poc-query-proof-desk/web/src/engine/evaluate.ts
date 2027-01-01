import { dateToDay, dayToDate, isDate, RELATIONS, type Db, type Row, type Snapshot, type Table, type Type, type Value } from "./data";
import { conjuncts, printOperand, QueryError, type Expr, type Operand, type Path, type Query } from "./lang";

/** True, false, or null for "cannot tell". */
export type Tri = boolean | null;
/** The empty side of a joined relation: there is no record, which is a fact and not a blank value. */
const ABSENT = Symbol("no record");
type Cell = Value | typeof ABSENT;
type Binding = Map<string, Row | typeof ABSENT>;
export type Seen = { text: string; blank: string | null };
type Env = { db: Db; snap: Snapshot; root: Row; joins: Binding; cautious: boolean; seen: Map<string, Seen> | null };
export type Compiled = { query: Query; db: Db; joins: string[][] };
export type Membership = { rows: number; listed: boolean; unsure: boolean };

const MAX_JOIN_ROWS = 20_000;

function near(word: string, options: string[]): string | null {
  const dist = (a: string, b: string) => {
    let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
    for (let i = 1; i <= a.length; i++) {
      const cur = [i];
      for (let j = 1; j <= b.length; j++) cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      prev = cur;
    }
    return prev[b.length];
  };
  const w = word.slice(0, 40);
  const best = options.map((o) => [dist(w, o), o] as const).sort((a, b) => a[0] - b[0])[0];
  return best && best[0] <= Math.max(2, w.length / 3) ? best[1] : null;
}

/** Where a path ends: a typed field, or a related table. */
export function resolve(db: Db, from: Table, segs: string[], pos: number): { table: Table; field: string | null; type: Type | null; many: string[][] } {
  let table = from;
  const many: string[][] = [];
  for (const [i, s] of segs.entries()) {
    const rel = Object.hasOwn(RELATIONS[table], s) ? RELATIONS[table][s] : null;
    if (rel) {
      if (rel.many) many.push(segs.slice(0, i + 1));
      table = rel.to;
      continue;
    }
    if (Object.hasOwn(db.schema[table], s)) {
      if (i < segs.length - 1) throw new QueryError(`${s} is a field, so nothing can follow it.`, pos);
      return { table, field: s, type: db.schema[table][s], many };
    }
    const guess = near(s, [...Object.keys(db.schema[table]), ...Object.keys(RELATIONS[table])]);
    throw new QueryError(`${table} has no field "${s.slice(0, 40)}".${guess ? ` Did you mean ${guess}?` : ""}`, pos);
  }
  return { table, field: null, type: null, many };
}

const A_TYPE: Record<Type, string> = { text: "text", number: "a number", date: "a date", bool: "true or false" };

export function compile(query: Query, db: Db): Compiled {
  const relation = (rel: string[], from: Table, pos: number): Table => {
    const r = resolve(db, from, rel, pos);
    if (r.field || !r.many.length || r.many[r.many.length - 1].length !== rel.length) throw new QueryError(`${rel.join(".")} is not a list of records. Use reports, trainings or devices.`, pos);
    return r.table;
  };
  const typeOf = (o: Operand, from: Table): Type => {
    switch (o.k) {
      case "lit": return o.type;
      case "today": return "date";
      case "count": {
        const to = relation(o.rel, from, o.pos);
        if (o.where) check(o.where, to);
        return "number";
      }
      case "coalesce": {
        const types = o.args.map((a) => typeOf(a, from));
        const main = types.find((t) => t !== "text") ?? "text";
        o.args.forEach((a, i) => same(a, types[i], main));
        return main;
      }
      case "add": {
        const l = typeOf(o.left, from);
        const r = typeOf(o.right, from);
        if (l === "number" && r === "number") return "number";
        if (l === "date" && r === "number") return "date";
        if (l === "date" && r === "date" && o.sign < 0) return "number";
        throw new QueryError(`Cannot ${o.sign > 0 ? "add" : "take"} ${A_TYPE[r]} ${o.sign > 0 ? "to" : "from"} ${A_TYPE[l]}.`, o.pos);
      }
      case "path": {
        const r = resolve(db, from, o.segs, o.pos);
        if (r.type) return r.type;
        const list = o.segs.join(".");
        throw new QueryError(r.many.length ? `${list} is a list of records. Use EXISTS(${list} WHERE ...) or a field of it.` : `${list} is a person. Name a field: ${list}.name.`, o.pos);
      }
    }
  };
  const same = (o: Operand, have: Type, want: Type) => {
    if (have === want) return;
    if (have === "text" && want === "date" && o.k === "lit") {
      if (isDate(o.value as string)) return;
      throw new QueryError(`'${String(o.value).slice(0, 30)}' is not a real date. Write it as '2026-03-02'.`, o.pos);
    }
    throw new QueryError(`${printOperand(o).slice(0, 60)} is ${A_TYPE[have]}, but the other side is ${A_TYPE[want]}.`, o.pos);
  };
  const pair = (a: Operand, b: Operand, from: Table): Type => {
    const ta = typeOf(a, from);
    const tb = typeOf(b, from);
    if (ta === "text" && tb === "date" && a.k === "lit") same(a, ta, tb);
    else same(b, tb, ta);
    return tb === "date" ? tb : ta;
  };
  const check = (e: Expr, from: Table): void => {
    switch (e.k) {
      case "and": case "or": e.items.forEach((i) => check(i, from)); break;
      case "not": check(e.item, from); break;
      case "cmp": {
        const t = pair(e.left, e.right, from);
        if ((t === "text" || t === "bool") && e.op !== "=" && e.op !== "!=") throw new QueryError(`${printOperand(e.left).slice(0, 60)} is ${A_TYPE[t]}, so only = and != make sense.`, e.left.pos);
        break;
      }
      case "null": {
        if (e.operand.k === "path") {
          const r = resolve(db, from, e.operand.segs, e.operand.pos);
          if (!r.field) {
            if (r.many.length) throw new QueryError(`${e.operand.segs.join(".")} is a list of records. Use NOT EXISTS(${e.operand.segs.join(".")}).`, e.operand.pos);
            break;
          }
        }
        typeOf(e.operand, from);
        break;
      }
      case "in": e.list.forEach((l) => pair(e.operand, l, from)); break;
      case "like": {
        const t = typeOf(e.operand, from);
        if (t !== "text") throw new QueryError(`LIKE works on text. ${printOperand(e.operand).slice(0, 60)} is ${A_TYPE[t]}.`, e.operand.pos);
        break;
      }
      case "exists": {
        const to = relation(e.rel, from, e.pos);
        if (e.where) check(e.where, to);
      }
    }
  };
  for (const s of query.select) typeOf(s, "employees");
  check(query.where, "employees");
  return { query, db, joins: joinsOf(db, "employees", query.where, query.select) };
}

const operandsOf = (e: Expr): Operand[] => {
  switch (e.k) {
    case "and": case "or": return e.items.flatMap(operandsOf);
    case "not": return operandsOf(e.item);
    case "cmp": return [e.left, e.right];
    case "null": case "like": return [e.operand];
    case "in": return [e.operand, ...e.list];
    case "exists": return [];
  }
};
export const pathsOf = (e: Expr): Path[] => {
  const walk = (o: Operand): Path[] =>
    o.k === "path" ? [o] : o.k === "add" ? [...walk(o.left), ...walk(o.right)] : o.k === "coalesce" ? o.args.flatMap(walk) : [];
  return operandsOf(e).flatMap(walk);
};

const joinCache = new WeakMap<Expr, string[][]>();
function joinsOf(db: Db, from: Table, where: Expr, select: Path[] = []): string[][] {
  const hit = select.length ? undefined : joinCache.get(where);
  if (hit) return hit;
  const found = new Map<string, string[]>();
  for (const p of [...pathsOf(where), ...select]) for (const m of resolve(db, from, p.segs, p.pos).many) found.set(m.join("."), m);
  const out = [...found.values()].sort((a, b) => a.length - b.length);
  if (!select.length) joinCache.set(where, out);
  return out;
}

const PREFIX: Record<Table, string> = { employees: "employee", trainings: "training", devices: "device" };

function walk(env: Env, segs: string[]): Cell {
  let row = env.root;
  let record = "";
  for (const [i, s] of segs.entries()) {
    const rel = Object.hasOwn(RELATIONS[row.table], s) ? RELATIONS[row.table][s] : null;
    if (!rel) {
      const v = row.fields[s] ?? null;
      if (env.seen) {
        const at = segs.join(".");
        env.seen.set(at, { text: `${at} is ${v === null ? "blank" : v}${record}`, blank: v === null ? at : null });
      }
      return v;
    }
    let next: Row | typeof ABSENT | undefined;
    if (rel.many) next = env.joins.get(segs.slice(0, i + 1).join("."));
    else next = env.snap.employees.get(row.fields[s === "manager" ? "manager_id" : "employee_id"] as string);
    if (next === ABSENT) {
      const list = segs.slice(0, i + 1).join(".");
      env.seen?.set(list, { text: `no ${list} record`, blank: null });
      return ABSENT;
    }
    if (!next) {
      const at = segs.slice(0, i + 1).join(".");
      env.seen?.set(at, { text: `${at} is blank`, blank: at });
      return null;
    }
    row = next;
    if (rel.many) record = ` (${row.fields.name ?? row.id})`;
  }
  return row.id;
}

function related(env: Env, rel: string[]): Row[] {
  let rows: Row[] = [env.root];
  for (const s of rel) {
    const many = RELATIONS[rows[0]?.table ?? "employees"][s]?.many;
    rows = rows.flatMap((r) => {
      if (many) return env.snap.many[s as keyof Snapshot["many"]].get(r.id) ?? [];
      const one = env.snap.employees.get(r.fields[s === "manager" ? "manager_id" : "employee_id"] as string);
      return one ? [one] : [];
    });
    if (!rows.length) break;
  }
  return rows;
}

/** Truth of an inner condition per related row, and how many blanks hide. */
function tally(env: Env, rel: string[], where: Expr | null): { yes: number; maybe: number; all: number } {
  const rows = related(env, rel);
  let yes = 0;
  let maybe = 0;
  const hits: string[] = [];
  for (const r of rows) {
    const seen = env.seen ? new Map<string, Seen>() : null;
    const t = where ? anyRow(env.db, env.snap, r, where, joinsOf(env.db, r.table, where), env.cautious, seen).truth : true;
    if (t === true) {
      yes++;
      if (env.seen && hits.length < 4) hits.push(String(r.fields.name ?? r.id));
    } else if (t === null) {
      maybe++;
      for (const s of seen?.values() ?? []) {
        if (s.blank) env.seen!.set(r.id + s.blank, { text: `${PREFIX[r.table]} ${r.fields.name ?? r.id}: ${s.text}`, blank: `${s.blank} of ${r.fields.name ?? `${PREFIX[r.table]} ${r.id}`}` });
      }
    }
  }
  env.seen?.set(rel.join(".") + "#", { text: rows.length ? `${yes} of ${rows.length} ${rel.join(".")} match${hits.length ? `: ${hits.join(", ")}${yes > hits.length ? ", ..." : ""}` : ""}` : `no ${rel.join(".")}`, blank: null });
  return { yes, maybe, all: rows.length };
}

function operand(env: Env, o: Operand): Cell {
  switch (o.k) {
    case "lit": return o.value;
    case "today": return env.snap.date;
    case "path": return walk(env, o.segs);
    case "count": {
      const t = tally(env, o.rel, o.where);
      return env.cautious && t.maybe ? null : t.yes;
    }
    case "coalesce": {
      let last: Cell = null;
      for (const a of o.args) {
        last = operand(env, a);
        if (last !== null && last !== ABSENT) return last;
      }
      return last;
    }
    case "add": {
      const l = operand(env, o.left);
      const r = operand(env, o.right);
      if (l === ABSENT || r === ABSENT) return ABSENT;
      if (l === null || r === null) return null;
      if (typeof l === "string") return typeof r === "string" ? dateToDay(l) - dateToDay(r) : dayToDate(dateToDay(l) + o.sign * (r as number));
      return (l as number) + o.sign * (r as number);
    }
  }
}

const compare = (op: string, a: string | number | boolean, b: string | number | boolean): boolean => {
  switch (op) {
    case "=": return a === b;
    case "!=": return a !== b;
    case "<": return a < b;
    case "<=": return a <= b;
    case ">": return a > b;
    default: return a >= b;
  }
};

/** SQL LIKE in time proportional to text length times pattern length. */
export function like(text: string, pattern: string): boolean {
  let row = [true];
  for (const [i, p] of [...pattern].entries()) row[i + 1] = row[i] && p === "%";
  for (const c of text) {
    const next = [false];
    for (const [i, p] of [...pattern].entries()) next[i + 1] = p === "%" ? next[i] || row[i + 1] : row[i] && (p === "_" || p === c);
    row = next;
  }
  return row[row.length - 1];
}

function truth(env: Env, e: Expr): Tri {
  // Plain SQL treats an empty joined row as unknown. The cautious reading knows there is no record.
  const unknown = (c: Cell): Tri => (c === ABSENT && env.cautious ? false : null);
  const flip = (t: Tri): Tri => (t === null ? null : !t);
  switch (e.k) {
    case "and": case "or": {
      const stop = e.k === "or";
      let out: Tri = !stop;
      for (const i of e.items) {
        const t = truth(env, i);
        if (t === stop) return stop;
        if (t === null) out = null;
      }
      return out;
    }
    case "not": return flip(truth(env, e.item));
    case "cmp": {
      const a = operand(env, e.left);
      const b = operand(env, e.right);
      if (a === ABSENT || b === ABSENT) return unknown(ABSENT);
      if (a === null || b === null) return null;
      return compare(e.op, a, b);
    }
    case "null": {
      const v = operand(env, e.operand);
      return (v === null || v === ABSENT) !== e.not;
    }
    case "in": {
      const v = operand(env, e.operand);
      if (v === null || v === ABSENT) return unknown(v);
      let hit: Tri = false;
      for (const l of e.list) {
        const x = operand(env, l);
        // One blank in the list makes "not in" unknown, as in SQL. The cautious reading knows when there is no record.
        if (x === null || x === ABSENT) { if (x === null || !env.cautious) hit = null; }
        else if (x === v) return !e.not;
      }
      return e.not ? flip(hit) : hit;
    }
    case "like": {
      const v = operand(env, e.operand);
      if (v === null || v === ABSENT) return unknown(v);
      return like(v as string, e.pattern) !== e.not;
    }
    case "exists": {
      const t = tally(env, e.rel, e.where);
      return t.yes > 0 ? true : env.cautious && t.maybe > 0 ? null : false;
    }
  }
}

function bindings(db: Db, snap: Snapshot, root: Row, joins: string[][]): Binding[] {
  let out: Binding[] = [new Map()];
  for (const j of joins) {
    const next: Binding[] = [];
    for (const b of out) {
      const env: Env = { db, snap, root, joins: b, cautious: false, seen: null };
      const parentId = j.length === 1 ? root.id : walk(env, j.slice(0, -1));
      const rows = typeof parentId === "string" ? snap.many[j[j.length - 1] as keyof Snapshot["many"]].get(parentId) : undefined;
      for (const r of rows?.length ? rows : [ABSENT] as const) next.push(new Map(b).set(j.join("."), r));
      if (next.length > MAX_JOIN_ROWS) throw new QueryError(`The joins make more than ${MAX_JOIN_ROWS.toLocaleString("en-US")} rows for one person. Use EXISTS instead.`, 0);
    }
    out = next;
  }
  return out;
}

function anyRow(db: Db, snap: Snapshot, root: Row, where: Expr, joins: string[][], cautious: boolean, seen: Map<string, Seen> | null): { truth: Tri; yes: number } {
  let out: Tri = false;
  let yes = 0;
  for (const b of bindings(db, snap, root, joins)) {
    const t = truth({ db, snap, root, joins: b, cautious, seen }, where);
    if (t === true) yes++;
    else if (t === null) out = null;
  }
  return { truth: yes ? true : out, yes };
}

export function membership(c: Compiled, snap: Snapshot, person: Row): Membership {
  const sql = anyRow(c.db, snap, person, c.query.where, c.joins, false, null);
  const careful = anyRow(c.db, snap, person, c.query.where, c.joins, true, null).truth;
  return { rows: sql.yes, listed: sql.yes > 0, unsure: careful !== sql.yes > 0 };
}

export type Step = { expr: Expr; truth: Tri; seen: Seen[] };

/** Each condition of the WHERE for one person, on the joined row that came closest. */
export function trace(c: Compiled, snap: Snapshot, person: Row): Step[] {
  const parts = conjuncts(c.query.where);
  let best: Step[] = [];
  let bestScore = Infinity;
  for (const joins of bindings(c.db, snap, person, c.joins)) {
    const steps = parts.map((expr) => {
      const seen = new Map<string, Seen>();
      const t = truth({ db: c.db, snap, root: person, joins, cautious: true, seen }, expr);
      return { expr, truth: t, seen: [...seen.values()] };
    });
    const score = steps.reduce((s, x) => s + (x.truth === false ? 1000 : x.truth === null ? 1 : 0), 0);
    if (score < bestScore) [best, bestScore] = [steps, score];
  }
  return best;
}

/** The rows the query returns, as the platform would show them. */
export function resultRows(c: Compiled, snap: Snapshot, limit: number): { id: string; cells: string[] }[] {
  const out: { id: string; cells: string[] }[] = [];
  for (const person of snap.employees.values()) {
    for (const joins of bindings(c.db, snap, person, c.joins)) {
      const env: Env = { db: c.db, snap, root: person, joins, cautious: false, seen: null };
      if (truth(env, c.query.where) !== true) continue;
      out.push({ id: person.id, cells: c.query.select.map((s) => { const v = walk(env, s.segs); return v === null || v === ABSENT ? "" : String(v); }) });
      if (out.length >= limit) return out;
    }
  }
  return out;
}
