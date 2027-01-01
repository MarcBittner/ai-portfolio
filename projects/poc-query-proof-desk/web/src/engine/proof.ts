import type { Db, Table } from "./data";
import { compile, membership, resolve, trace, type Compiled } from "./evaluate";
import { allOf, conjuncts, printExpr, type Expr, type Operand, type Query } from "./lang";
import type { Case } from "./samples";

export type Person = { id: string; name: string; rows: number; listed: boolean; unsure: boolean };
export type CaseResult = Case & Person & { pass: boolean };
export type Open = Person & { blanks: string[] };
export type Untested = { text: string; example: string | null };
export type Proof = {
  compiled: Compiled;
  people: Person[];
  cases: CaseResult[];
  repeated: Person[];
  /** People whose answer hangs on a blank value and about whom the prospect has said nothing. */
  open: Open[];
  notes: string[];
  untested: Untested[];
};

export const nameOf = (fields: Record<string, unknown>, id: string) => String(fields.name ?? id);

export function everyone(c: Compiled, date: string): Person[] {
  const snap = c.db.asOf(date);
  return [...snap.employees.values()].map((e) => ({ id: e.id, name: nameOf(e.fields, e.id), ...membership(c, snap, e) }));
}

const TO: Record<string, Table> = { reports: "employees", manager: "employees", employee: "employees", trainings: "trainings", devices: "devices" };
const target = (rel: string[]) => TO[rel[rel.length - 1]];

function valueNotes(db: Db, e: Expr, from: Table): string[] {
  const inner = (o: Operand): string[] => (o.k === "count" && o.where ? valueNotes(db, o.where, target(o.rel)) : []);
  const miss = (a: Operand, b: Operand): string[] => {
    if (a.k !== "path" || b.k !== "lit" || typeof b.value !== "string") return [];
    const at = resolve(db, from, a.segs, a.pos);
    if (at.type !== "text") return [];
    const have = db.values(at.table, at.field!);
    if (have.has(b.value)) return [];
    const some = [...have].filter((v) => v !== null).sort().slice(0, 6).join(", ");
    return [`No record has ${a.segs.join(".")} '${b.value.slice(0, 40)}'. ${some ? `The data holds: ${some}.` : "That column is empty."}`];
  };
  switch (e.k) {
    case "and": case "or": return e.items.flatMap((i) => valueNotes(db, i, from));
    case "not": return valueNotes(db, e.item, from);
    case "cmp": return [...miss(e.left, e.right), ...miss(e.right, e.left), ...inner(e.left), ...inner(e.right)];
    case "in": return e.list.flatMap((l) => miss(e.operand, l));
    case "exists": return e.where ? valueNotes(db, e.where, target(e.rel)) : [];
    default: return [];
  }
}

/** Every version of the condition with exactly one part taken out. */
function without(e: Expr): { removed: Expr; rest: Expr | null }[] {
  const parts = conjuncts(e);
  return parts.flatMap((p, i) => {
    const others = parts.filter((_, j) => j !== i);
    const put = (x: Expr) => allOf(parts.map((q, j) => (j === i ? x : q)));
    const out = [{ removed: p, rest: others.length ? allOf(others) : null }];
    const neg = p.k === "not" && p.item.k === "exists";
    const ex = neg ? (p as { item: Expr }).item : p;
    if (ex.k === "exists" && ex.where) {
      for (const w of without(ex.where)) {
        const changed: Expr = { ...ex, where: w.rest };
        out.push({ removed: w.removed, rest: put(neg ? { k: "not", item: changed } : changed) });
      }
    }
    return out;
  });
}

export function prove(query: Query, db: Db, date: string, cases: Case[]): Proof {
  const compiled = compile(query, db);
  const snap = db.asOf(date);
  const people = everyone(compiled, date);
  const byId = new Map(people.map((p) => [p.id, p]));
  const named = new Set(cases.map((c) => c.personId));
  const results = cases.flatMap((c) => {
    const p = byId.get(c.personId);
    return p ? [{ ...c, ...p, pass: p.listed === c.expect }] : [];
  });
  const open = people
    .filter((p) => p.unsure && !named.has(p.id))
    .map((p) => ({ ...p, blanks: blanksOf(compiled, date, p.id) }));

  const untested: Untested[] = [];
  if (results.length && results.every((r) => r.pass)) {
    for (const w of without(query.where)) {
      if (!w.rest) continue;
      const c = compile({ ...query, where: w.rest }, db);
      const stillPass = results.every((r) => membership(c, snap, snap.employees.get(r.id)!).listed === r.expect);
      if (!stillPass) continue;
      const other = people.find((p) => membership(c, snap, snap.employees.get(p.id)!).listed !== p.listed);
      untested.push({ text: printExpr(w.removed), example: other?.id ?? null });
    }
  }
  return {
    compiled, people, cases: results, open, untested,
    repeated: people.filter((p) => p.rows > 1),
    notes: [...new Set(valueNotes(db, query.where, "employees"))],
  };
}

export function blanksOf(c: Compiled, date: string, id: string): string[] {
  const snap = c.db.asOf(date);
  const steps = trace(c, snap, snap.employees.get(id)!);
  return [...new Set(steps.filter((s) => s.truth === null).flatMap((s) => s.seen.flatMap((x) => (x.blank ? [x.blank] : []))))];
}
