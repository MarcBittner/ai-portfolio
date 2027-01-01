import type { PGlite } from "@electric-sql/pglite";
import { lit, q, rel } from "./inspect";
import { ownCondition } from "./predicate";
import { ROLES } from "./types";
import type { Agreement, Column, Relation, Role, Schema } from "./types";

export interface Person { role: Role; id: string | null; label: string; claims: Record<string, unknown> }

const VISITOR: Person = { role: "visitor", id: null, label: "Visitor with only the public key", claims: { role: "anon" } };

async function newUser(db: PGlite, email: string): Promise<string> {
  const { rows } = await db.query<{ id: string }>("insert into auth.users (email) values ($1) returning id", [email]);
  return rows[0].id;
}

/** Two colleagues usually have these in common. Invented rows share them, so a rule like "same school" shows what it opens. */
const SHARED = /school|district|organi[sz]ation|^org|tenant|team|group|region|site/;

/** A plausible value for a column nobody gave us. `n` keeps unique columns apart. */
function sampleValue(c: Column, n: number): string | null {
  const said = c.checks.flatMap((k) => [...k.matchAll(/'((?:[^']|'')*)'/g)].map((m) => m[1]));
  if (c.enumLabels.length) return c.enumLabels[0];
  if (said.length) return said[0];
  const t = c.type;
  if (t === "uuid") return `00000000-0000-4000-9000-${String(n).padStart(12, "0")}`;
  if (/^(smallint|integer|bigint|numeric|real|double)/.test(t)) return String(c.unique ? 9000 + n : Number(/\d+/.exec(c.checks[0] ?? "")?.[0] ?? 1));
  if (t === "boolean") return n % 2 ? "true" : "false";
  if (/^(timestamp|date)/.test(t)) return "2026-09-01";
  if (/^time/.test(t)) return "09:00";
  if (/^jsonb?$/.test(t)) return "{}";
  if (t.endsWith("[]")) return "{}";
  if (/^(text|character|citext)/.test(t)) return /email/.test(c.name) ? `sample${n}@example.org` : !c.unique && SHARED.test(c.name) ? `Sample ${c.name}` : `Sample ${n}`;
  return null;
}

async function addRow(db: PGlite, s: Schema, a: Agreement, r: Relation, user: string | null, n: number, fixed: Record<string, string> = {}) {
  const link = a.rules[r.name]?.link;
  const set: Record<string, string> = {};
  const first = link?.steps[0];
  for (const c of r.columns) {
    if (c.generated) continue;
    const fk = r.fks.find((f) => f.column === c.name);
    if (fixed[c.name] !== undefined) set[c.name] = fixed[c.name];
    else if (link && !first && c.name === link.owner && user) set[c.name] = user;
    else if (first && c.name === first.column && user && first.table !== r.name) {
      const own = ownCondition({ steps: link!.steps.slice(1), owner: link!.owner }, "t", lit(user));
      const { rows } = await db.query<{ v: string }>(`select t.${q(first.key)}::text as v from ${rel(first.table)} t where ${own} order by t.ctid limit 1`);
      // A table reached through its own members (the key itself): the member row is added later.
      if (!rows[0] && fk) throw new Error(`no row in ${first.table} belongs to this person yet`);
      if (rows[0]) set[c.name] = rows[0].v;
    } else if (fk && c.notNull) {
      const from = fk.schema === "public" ? rel(fk.table) : `${q(fk.schema)}.${q(fk.table)}`;
      const { rows } = await db.query<{ v: string }>(`select t.${q(fk.key)}::text as v from ${from} t order by t.ctid limit 1 offset $1`, [n % 2]);
      if (!rows[0]) throw new Error(`${fk.table} has no row to point at`);
      set[c.name] = rows[0].v;
    } else if (c.name === a.rules[r.name]?.flag) set[c.name] = n % 2 ? "true" : "false";
    else if (c.default === null && !fk) {
      const v = sampleValue(c, n);
      if (v !== null) set[c.name] = v;
    }
  }
  const names = Object.keys(set);
  await db.query(names.length
    ? `insert into ${rel(r.name)} (${names.map(q).join(", ")}) values (${names.map((k) => lit(set[k])).join(", ")})`
    : `insert into ${rel(r.name)} default values`);
}

/** Chooses who knocks on the door, and adds invented rows where a promise could not be tried without them. */
export async function setScene(db: PGlite, s: Schema, a: Agreement): Promise<{ people: Person[]; notes: Record<string, string> }> {
  const notes: Record<string, string> = {};
  const mark = a.staff;
  const staffSql = mark.kind === "column"
    ? `exists (select 1 from ${rel(mark.table)} m where m.${q(mark.key)} = u.id and m.${q(mark.column)}::text = ${lit(mark.value)})`
    : `u.raw_app_meta_data ->> ${lit(mark.key)} = ${lit(mark.value)}`;
  const isStaff = async () => (await db.query<{ id: string }>(`select u.id from auth.users u where ${staffSql} order by u.id limit 1`)).rows[0]?.id;

  let staffId = await isStaff();
  const spare = (await db.query<{ id: string }>(`select u.id from auth.users u where not ${staffSql} order by u.created_at, u.id`)).rows.map((x) => x.id);
  const linked = s.relations.filter((r) => r.kind === "table" && a.rules[r.name]?.link);
  const owned = new Map<string, number>();
  for (const id of spare.slice(0, 50)) {
    let n = 0;
    for (const r of linked) {
      n += (await db.query<{ n: number }>(`select count(*)::int as n from ${rel(r.name)} t where ${ownCondition(a.rules[r.name].link!, "t", lit(id))}`)).rows[0].n;
    }
    owned.set(id, n);
  }
  const educators = [...owned.keys()].sort((x, y) => owned.get(y)! - owned.get(x)!).slice(0, 2);
  for (const name of ["sample-educator-1", "sample-educator-2"].slice(educators.length)) educators.push(await newUser(db, `${name}@example.org`));
  if (!staffId) {
    staffId = await newUser(db, "sample-staff@example.org");
    if (mark.kind === "claim") {
      await db.query("update auth.users set raw_app_meta_data = jsonb_build_object($1::text, $2::text) where id = $3", [mark.key, mark.value, staffId]);
    } else {
      try {
        const r = s.relations.find((x) => x.name === mark.table)!;
        const there = await db.query(`update ${rel(mark.table)} set ${q(mark.column)} = ${lit(mark.value)} where ${q(mark.key)} = ${lit(staffId)}`);
        if (!there.affectedRows) await addRow(db, s, a, r, staffId, 3, { [mark.key]: staffId, [mark.column]: mark.value });
      } catch (e) {
        notes[""] = `No staff account could be made: ${(e as Error).message}`;
      }
    }
  }

  // Several passes, because a child row needs its parent first.
  const counts = async (r: Relation, id: string) => {
    const link = a.rules[r.name].link;
    const own = link ? ownCondition(link, "t", lit(id)) : "false";
    return (await db.query<{ total: number; own: number }>(`select count(*)::int as total, count(*) filter (where ${own})::int as own from ${rel(r.name)} t`)).rows[0];
  };
  let n = 1;
  for (let pass = 0; pass < 4; pass++) {
    for (const r of s.relations.filter((x) => x.kind === "table" && a.rules[x.name])) {
      const rule = a.rules[r.name];
      const needsOwn = ROLES.some((role) => Object.values(rule.scopes[role]).includes("own")) && !!rule.link;
      for (const id of educators) {
        const c = await counts(r, id);
        if (needsOwn ? c.own > 0 : c.total > 1) continue;
        try {
          await addRow(db, s, a, r, id, n++);
          delete notes[r.name];
        } catch (e) {
          notes[r.name] = `No sample row could be made here: ${(e as Error).message}. Add an insert for this table to the SQL.`;
        }
      }
    }
  }

  // "Flagged rows only" can be tried only with a row on each side of the flag.
  for (const r of s.relations.filter((x) => x.kind === "table" && a.rules[x.name]?.flag)) {
    const rule = a.rules[r.name];
    if (!ROLES.some((role) => Object.values(rule.scopes[role]).includes("flagged"))) continue;
    for (const value of ["true", "false"]) {
      const { rows } = await db.query(`select 1 from ${rel(r.name)} t where ${q(rule.flag!)} is ${value} limit 1`);
      if (rows.length) continue;
      try {
        await addRow(db, s, a, r, educators[0], n++, { [rule.flag!]: value });
      } catch (e) {
        notes[r.name] = `No sample row could be made here: ${(e as Error).message}. Add an insert for this table to the SQL.`;
      }
    }
  }

  const people: Person[] = [VISITOR];
  for (const [i, id] of [...educators, staffId].entries()) {
    const u = (await db.query<{ email: string; app: object; meta: object }>("select email, raw_app_meta_data as app, raw_user_meta_data as meta from auth.users where id = $1", [id])).rows[0];
    people.push({
      role: i < 2 ? "educator" : "staff", id, label: `${i < 2 ? "Educator" : "Staff"} ${u.email ?? id}`,
      claims: { sub: id, role: "authenticated", email: u.email, app_metadata: u.app ?? {}, user_metadata: u.meta ?? {} },
    });
  }
  return { people, notes };
}
