import type { Db, Row, Table } from "./data";
import { compile, membership, pathsOf, resolve } from "./evaluate";
import { allOf, conjuncts, printExpr, printQuery, type Expr, type Operand, type Path, type Query } from "./lang";
import { everyone, nameOf } from "./proof";
import type { Case } from "./samples";

export type Edit = { text: string; cost: number; exception: boolean };
export type Fix = {
  passes: boolean;
  query: string;
  edits: Edit[];
  /** Ids of named people still wrong, or still listed more than once. */
  stillWrong: string[];
  /** Ids of everybody the query lists more than once, when no fix was found. */
  stillTwice: string[];
  /** People outside the named cases whose answer changes with this fix. */
  alsoChanged: { id: string; name: string; listed: boolean }[];
  /** A fix of equal cost that also passes but answers differently for these people. */
  rival: { query: string; differs: string[] } | null;
  tried: number;
};
type Candidate = Edit & { query: Query };
type Node = { query: Query; text: string; edits: Edit[]; cost: number };

const MAX_COST = 5;
const MAX_TRIED = 3000;
const EXCEPTION_COST = 3;

const isPath = (o: Operand): o is Path => o.k === "path";
const not = (item: Expr): Expr => ({ k: "not", item });

function stripOperand(o: Operand, n: number): Operand {
  if (isPath(o)) return { ...o, segs: o.segs.slice(n) };
  if (o.k === "add") return { ...o, left: stripOperand(o.left, n), right: stripOperand(o.right, n) };
  if (o.k === "coalesce") return { ...o, args: o.args.map((a) => stripOperand(a, n)) };
  return o;
}
function strip(e: Expr, n: number): Expr {
  switch (e.k) {
    case "and": case "or": return { ...e, items: e.items.map((i) => strip(i, n)) };
    case "not": return { ...e, item: strip(e.item, n) };
    case "cmp": return { ...e, left: stripOperand(e.left, n), right: stripOperand(e.right, n) };
    case "exists": return e;
    case "in": return { ...e, operand: stripOperand(e.operand, n), list: e.list.map((o) => stripOperand(o, n)) };
    default: return { ...e, operand: stripOperand(e.operand, n) };
  }
}

/** A condition that looks into related records itself cannot move inside another EXISTS. */
function looksInside(e: Expr): boolean {
  const counts = (o: Operand): boolean => o.k === "count" || (o.k === "add" ? counts(o.left) || counts(o.right) : o.k === "coalesce" && o.args.some(counts));
  switch (e.k) {
    case "and": case "or": return e.items.some(looksInside);
    case "not": return looksInside(e.item);
    case "exists": return true;
    case "cmp": return counts(e.left) || counts(e.right);
    case "in": return counts(e.operand) || e.list.some(counts);
    default: return counts(e.operand);
  }
}

/** "No such record" written as IS NULL on a join becomes "no record with a value". */
function asNever(inner: Expr[]): Expr[] | null {
  const at = inner.findIndex((i) => i.k === "null" && !i.not && isPath(i.operand));
  return at < 0 ? null : inner.map((i, j) => (j === at ? { ...(i as Expr & { k: "null" }), not: true } : i));
}

function candidates(q: Query, db: Db, wronglyListed: Row[]): Candidate[] {
  const top = conjuncts(q.where);
  const out: Candidate[] = [];
  const add = (where: Expr, text: string, cost = 1, exception = false, select = q.select) => out.push({ query: { select, where }, text, cost, exception });
  const swap = (i: number, e: Expr) => allOf(top.map((t, j) => (j === i ? e : t)));

  const groups = new Map<string, number[]>();
  top.forEach((t, i) => {
    if (looksInside(t)) return;
    const paths = pathsOf(t);
    const rels = new Set(paths.map((p) => resolve(db, "employees", p.segs, p.pos).many[0]?.join(".") ?? ""));
    const only = [...rels][0];
    if (rels.size === 1 && only && !only.includes(".")) groups.set(only, [...(groups.get(only) ?? []), i]);
  });
  for (const [rel, idx] of groups) {
    const inner = idx.map((i) => strip(top[i], 1));
    const select = q.select.filter((s) => s.segs[0] !== rel);
    const keep = select.length ? select : [{ k: "path", segs: ["name"], pos: 0 } as Path];
    const rebuild = (e: Expr) => allOf(top.flatMap((t, i) => (i === idx[0] ? [e] : idx.includes(i) ? [] : [t])));
    add(rebuild({ k: "exists", rel: [rel], where: allOf(inner), pos: 0 }),
      `Ask whether one matching ${rel} record exists instead of joining them all. Each person comes back once, and people without a record no longer slip in.`, 1, false, keep);
    const never = asNever(inner);
    if (never) add(rebuild(not({ k: "exists", rel: [rel], where: allOf(never), pos: 0 })),
      `Ask that no finished ${rel} record exists. That also catches people who have no record at all.`, 1, false, keep);
  }

  const leafEdits = (items: Expr[], from: Table, put: (i: number, e: Expr) => Expr) => {
    items.forEach((e, i) => {
      if (e.k !== "cmp" && e.k !== "in" && e.k !== "like") return;
      const sides: Operand[] = e.k === "cmp" ? [e.left, e.right] : [e.operand];
      for (const [side, o] of sides.entries()) {
        if (!isPath(o)) continue;
        const at = resolve(db, from, o.segs, o.pos);
        if (at.many.length) continue;
        const label = o.segs.join(".");
        if (o.segs.length > 1 || db.values(at.table, at.field!).has(null)) {
          add(put(i, { k: "or", items: [e, { k: "null", operand: o, not: false }] }), `Count people whose ${label} is blank as matching.`);
          if (e.k === "cmp" && at.type === "date") {
            for (const [f, type] of Object.entries(db.schema[at.table])) {
              if (type !== "date" || f === at.field) continue;
              const wrapped: Operand = { k: "coalesce", args: [o, { ...o, segs: [...o.segs.slice(0, -1), f] }], pos: o.pos };
              add(put(i, side === 0 ? { ...e, left: wrapped } : { ...e, right: wrapped }), `Where ${label} is blank, use ${f} instead.`);
            }
          }
        }
      }
      if (e.k === "cmp") {
        const flip = ({ "<": "<=", "<=": "<", ">": ">=", ">=": ">" } as const)[e.op as "<"];
        if (flip) add(put(i, { ...e, op: flip }), `Move the edge by one: ${printExpr(e)} becomes ${flip}.`);
      }
    });
  };
  leafEdits(top, "employees", swap);

  top.forEach((t, i) => {
    const neg = t.k === "not";
    const ex = neg ? t.item : t;
    if (ex.k !== "exists" || !ex.where) return;
    const inner = conjuncts(ex.where);
    const to = resolve(db, "employees", ex.rel, ex.pos).table;
    const wrap = (where: Expr): Expr => (neg ? not({ ...ex, where }) : { ...ex, where });
    leafEdits(inner, to, (j, e) => swap(i, wrap(allOf(inner.map((x, k) => (k === j ? e : x))))));
    const never = neg ? null : asNever(inner);
    if (never) add(swap(i, not({ ...ex, where: allOf(never) })), `Ask that no finished ${ex.rel.join(".")} record exists. That also catches people who have no record at all.`);
    if (to !== "employees") return;
    for (const own of top) {
      if (own.k !== "cmp" || !isPath(own.left) || own.left.segs.length !== 1 || own.right.k !== "lit") continue;
      const field = own.left.segs[0];
      if (inner.some((x) => pathsOf(x).some((p) => p.segs[0] === field))) continue;
      add(swap(i, wrap(allOf([...inner, own]))), `Hold the ${ex.rel.join(".")} to the same rule as the person: ${printExpr(own)}.`);
    }
  });

  for (const person of wronglyListed) {
    const all = [...db.asOf("9999-12-31").employees.values()];
    let best: { field: string; holders: number } | null = null;
    for (const [field, type] of Object.entries(db.schema.employees)) {
      const v = person.fields[field];
      if (type !== "text" || v === null || ["id", "name", "manager_id"].includes(field)) continue;
      const holders = all.filter((e) => e.fields[field] === v).length;
      if (!best || holders < best.holders) best = { field, holders };
    }
    if (!best) continue;
    const path: Path = { k: "path", segs: [best.field], pos: 0 };
    const e: Expr = { k: "cmp", op: "!=", left: path, right: { k: "lit", type: "text", value: person.fields[best.field], pos: 0 } };
    const where = (db.values("employees", best.field).has(null) ? { k: "or", items: [e, { k: "null", operand: path, not: false }] } : e) as Expr;
    add(allOf([...top, where]), `Make an exception: ${printExpr(e)}. It rests on one person, ${nameOf(person.fields, person.id)}, so ask the prospect whether it is the real rule.`, EXCEPTION_COST, true);
  }
  return out;
}

/** Cheapest set of edits under which each named person comes out right and nobody is listed twice. */
export function findFix(start: Query, db: Db, date: string, cases: Case[]): Fix {
  const snap = db.asOf(date);
  const known = cases.filter((c) => snap.employees.has(c.personId));
  const original = new Map(everyone(compile(start, db), date).map((p) => [p.id, p]));
  const judge = (q: Query) => {
    const c = compile(q, db);
    const results = known.map((k) => ({ k, m: membership(c, snap, snap.employees.get(k.personId)!) }));
    return {
      wrong: results.filter((r) => r.m.listed !== r.k.expect || r.m.rows > 1).map((r) => r.k.personId),
      listed: results.filter((r) => r.m.listed && !r.k.expect).map((r) => snap.employees.get(r.k.personId)!),
    };
  };
  const finish = (n: Node, wrong: string[], passes: boolean, rival: Fix["rival"]): Fix => {
    const named = new Set(known.map((k) => k.personId));
    const after = everyone(compile(n.query, db), date);
    return {
      passes, query: n.text, edits: n.edits, stillWrong: wrong, rival, tried,
      stillTwice: passes ? [] : after.filter((p) => p.rows > 1).map((p) => p.id),
      alsoChanged: after.filter((p) => !named.has(p.id) && p.listed !== original.get(p.id)!.listed).map(({ id, name, listed }) => ({ id, name, listed })),
    };
  };

  let tried = 0;
  const first: Node = { query: start, text: printQuery(start), edits: [], cost: 0 };
  const byCost: Node[][] = Array.from({ length: MAX_COST + 1 }, () => []);
  byCost[0].push(first);
  const done = new Set<string>();
  let closest = { node: first, wrong: judge(start).wrong };
  for (let cost = 0; cost <= MAX_COST; cost++) {
    const passing: { node: Node; list: string; open: number }[] = [];
    for (const node of byCost[cost]) {
      if (done.has(node.text) || tried >= MAX_TRIED) continue;
      done.add(node.text);
      tried++;
      const { wrong, listed } = judge(node.query);
      if (wrong.length < closest.wrong.length) closest = { node, wrong };
      if (!wrong.length) {
        const all = everyone(compile(node.query, db), date);
        if (all.every((p) => p.rows < 2)) passing.push({ node, list: all.filter((p) => p.listed).map((p) => p.id).join(), open: all.filter((p) => p.unsure).length });
      }
      for (const c of candidates(node.query, db, listed)) {
        const at = cost + c.cost;
        if (at > MAX_COST) continue;
        const text = printQuery(c.query);
        if (!done.has(text)) byCost[at].push({ query: c.query, text, cost: at, edits: [...node.edits, { text: c.text, cost: c.cost, exception: c.exception }] });
      }
    }
    if (passing.length) {
      passing.sort((a, b) => a.open - b.open);
      const win = passing[0];
      const other = passing.find((p) => p.list !== win.list);
      const split = (s: string) => new Set(s ? s.split(",") : []);
      let rival: Fix["rival"] = null;
      if (other) {
        const [a, b] = [split(win.list), split(other.list)];
        rival = { query: other.node.text, differs: [...new Set([...a, ...b])].filter((id) => a.has(id) !== b.has(id)) };
      }
      return finish(win.node, [], true, rival);
    }
  }
  return finish(closest.node, closest.wrong, false, null);
}
