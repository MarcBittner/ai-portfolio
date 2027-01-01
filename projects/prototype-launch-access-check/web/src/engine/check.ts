import type { PGlite } from "@electric-sql/pglite";
import { granted, lit, q, rel } from "./inspect";
import type { Person } from "./people";
import { condition } from "./predicate";
import { ACTIONS, ROLES } from "./types";
import type { Action, Agreement, Cell, Evidence, Extra, Finding, Relation, Role, Rule, Schema, Status } from "./types";

/** Writes are tried on at most this many rows a person may touch and as many they may not. Reads see every row. */
export const WRITE_ROWS = 6;

const COMMANDS = { read: "SELECT", add: "INSERT", change: "UPDATE", remove: "DELETE" } as const;
const WORDS: Record<Action, string> = { read: "read", add: "add", change: "change", remove: "delete" };
export const dbRole = (role: Role) => (role === "visitor" ? "anon" : "authenticated");

interface PgError { code?: string; message: string }
interface Answer { rows: Record<string, string | null>[]; affected: number; error: PgError | null }
interface Row { id: string; json: string; pk: string; may: Record<Action, boolean> }
interface Outcome { leaked: Row[]; blocked: Row[]; inside: number; outside: number; odd: PgError | null; leakEvidence?: Evidence; lockEvidence?: Evidence }

/** A constraint is looked at only after the access rules let the row pass, so 23xxx means the door was open. */
const passed = (a: Answer) => (a.error ? /^23/.test(a.error.code ?? "") : a.affected > 0);
/** Refusals: no permission or a rule said no (42501), or a trigger raised its own exception (P0001). */
const refused = (e: PgError | null) => !!e && (e.code === "42501" || e.code === "P0001");

const NO_RULE = "Row level security is on and no rule on this table allows anyone to ";
const noRule = (whys: string[]) => {
  const words = whys.filter((w) => w.startsWith(NO_RULE)).map((w) => w.slice(NO_RULE.length, -1));
  return words.length ? [`${NO_RULE}${joinWords(words, "or")}.`] : [];
};

export function joinWords(words: string[], last = "and"): string {
  return words.length < 2 ? (words[0] ?? "") : `${words.slice(0, -1).join(", ")} ${last} ${words[words.length - 1]}`;
}

export class Checker {
  requests = 0;
  constructor(private db: PGlite, private schema: Schema, private agreement: Agreement, private people: Person[], private notes: Record<string, string>) {}

  /** One request as one person, the way the data API makes it: own transaction, role and claims set first. Always rolled back. */
  private async as(person: Person, sql: string, before: string[] = [], after?: () => Promise<void>): Promise<Answer> {
    this.requests++;
    await this.db.exec("begin");
    try {
      for (const b of before) await this.db.exec(b);
      await this.db.query("select set_config('request.jwt.claims', $1, true)", [JSON.stringify(person.claims)]);
      await this.db.exec(`set local role ${dbRole(person.role)}`);
      const r = await this.db.query<Record<string, string | null>>(sql);
      const answer = { rows: r.rows, affected: r.affectedRows ?? 0, error: null };
      if (after) {
        await this.db.exec("reset role");
        await after();
      }
      return answer;
    } catch (e) {
      const err = e as PgError;
      return { rows: [], affected: 0, error: { code: err.code, message: err.message } };
    } finally {
      await this.db.exec("rollback");
    }
  }

  private async privileged(r: Relation, role: Role, action: Action): Promise<string[]> {
    const { rows } = await this.db.query<{ name: string }>(
      `select a.attname as name from pg_attribute a where a.attrelid = $1::regclass and a.attnum > 0 and not a.attisdropped
         and ${action === "remove" ? "has_table_privilege($2, a.attrelid, 'DELETE')" : `has_column_privilege($2, a.attrelid, a.attnum, '${COMMANDS[action]}')`}
         and has_schema_privilege($2, 'public', 'USAGE') order by a.attnum`, [rel(r.name), dbRole(role)]);
    return rows.map((x) => x.name);
  }

  private async rowsFor(r: Relation, rule: Rule, person: Person): Promise<Row[]> {
    const user = person.id ? lit(person.id) : null;
    const pk = r.columns.filter((c) => c.pk).map((c) => lit(c.name));
    const { rows } = await this.db.query<Row & Record<string, unknown>>(`
      select ${r.kind === "table" ? "t.ctid::text" : "to_jsonb(t)::text"} as id, to_jsonb(t)::text as json,
        ${pk.length ? `(select jsonb_object_agg(k, to_jsonb(t) -> k) from unnest(array[${pk.join(", ")}]) k)::text` : "''"} as pk,
        ${ACTIONS.map((a) => `${condition(rule, granted(rule, person.role, a), "t", user)} as may_${a}`).join(", ")}
      from ${rel(r.name)} t`);
    return rows.map((x) => ({
      id: x.id, json: x.json, pk: x.pk,
      may: Object.fromEntries(ACTIONS.map((a) => [a, x[`may_${a}`] as boolean])) as Record<Action, boolean>,
    }));
  }

  private evidence(person: Person, r: Relation, action: Action, sql: string, said: string, rows: Evidence["rows"] = [], row?: Row): Evidence {
    const path = `/rest/v1/${r.name}`;
    const key = r.columns.filter((c) => c.pk).map((c) => c.name);
    const filter = row && key.length ? `?${key.map((k) => `${k}=eq.${JSON.parse(row.json)[k]}`).join("&")}` : "";
    return {
      who: person.label, said, rows,
      sql: `begin;\nselect set_config('request.jwt.claims', ${lit(JSON.stringify(person.claims))}, true);\nset local role ${dbRole(person.role)};\n${sql};\nrollback;`,
      http: { read: `GET ${path}?select=*`, add: `POST ${path}`, change: `PATCH ${path}${filter}`, remove: `DELETE ${path}${filter}` }[action],
    };
  }

  private insertOf(r: Relation, rule: Rule, row: Row, allowed: string[], set: Record<string, string> = {}): string {
    const fixed: Record<string, string> = { ...set };
    const keys = r.columns.filter((c) => c.pk);
    const names = r.columns.filter((c) => !c.generated && (allowed.includes(c.name) || set[c.name] !== undefined)).filter((c) => {
      if (set[c.name] !== undefined) return true;
      if (rule.locked.includes(c.name)) return false;
      if (keys.length !== 1 || !c.pk || r.fks.some((f) => f.column === c.name) || rule.link?.owner === c.name) return true;
      if (c.default !== null) return false;
      if (c.type === "uuid") fixed[c.name] = crypto.randomUUID();
      else if (/^(smallint|integer|bigint)/.test(c.type)) fixed[c.name] = "30000";
      else if (/^(text|character)/.test(c.type)) fixed[c.name] = `new-${Math.random().toString(36).slice(2, 8)}`;
      return true;
    }).map((c) => c.name);
    const values = names.map((n) => (fixed[n] !== undefined ? lit(fixed[n]) : `r.${q(n)}`));
    return `insert into ${rel(r.name)} (${names.map(q).join(", ")}) select ${values.join(", ")} from jsonb_populate_record(null::${rel(r.name)}, ${lit(row.json)}) r`;
  }

  /** Everything one person tries on one relation with one action, next to what the agreement says they may. */
  private async tryAction(person: Person, r: Relation, rule: Rule, action: Action): Promise<Outcome> {
    const all = await this.rowsFor(r, rule, person);
    const inside = all.filter((x) => x.may[action]);
    const outside = all.filter((x) => !x.may[action]);
    const out: Outcome = { leaked: [], blocked: [], inside: inside.length, outside: outside.length, odd: null };
    const allowed = await this.privileged(r, person.role, action);
    const readable = action === "read" ? allowed : await this.privileged(r, person.role, "read");
    // ctid can be read only with a grant on the whole table. Which rows are visible does not depend on it.
    const open = readable.length && readable.length < r.columns.length ? [`grant select on ${rel(r.name)} to ${dbRole(person.role)}`] : [];

    if (action === "read") {
      const id = r.kind === "table" ? "t.ctid::text" : "to_jsonb(t)::text";
      const plain = `select ${allowed.length && allowed.length < r.columns.length ? allowed.map(q).join(", ") : "*"} from ${rel(r.name)}`;
      const a = allowed.length
        ? await this.as(person, `select ${id} as "#", ${allowed.map((c) => `t.${q(c)}::text as ${q(c)}`).join(", ")} from ${rel(r.name)} t`, open)
        : await this.as(person, plain);
      const got = new Map(a.rows.map(({ "#": key, ...rest }) => [key, rest]));
      out.leaked = outside.filter((x) => got.has(x.id));
      out.blocked = inside.filter((x) => !got.has(x.id));
      if (a.error && !refused(a.error)) out.odd = a.error;
      const n = a.rows.length;
      const said = a.error ? a.error.message : `${n} of ${all.length} rows came back`;
      if (out.leaked.length) out.leakEvidence = this.evidence(person, r, action, plain, `${said}. ${out.leaked.length} of them ${out.leaked.length === 1 ? "is" : "are"} not for this person.`, out.leaked.slice(0, 3).map((x) => got.get(x.id)!));
      if (out.blocked.length) out.lockEvidence = this.evidence(person, r, action, plain, a.error ? said : `${said}. This person is missing ${out.blocked.length}.`);
      return out;
    }

    if (r.kind !== "table") {
      // Only a view with its owner's rights gets here; a write through it goes round the rules of the table behind it.
      const col = allowed.find((c) => !r.columns.find((x) => x.name === c)?.pk) ?? allowed[0];
      const sample = all[0];
      if (!allowed.length || !sample) return out;
      const sql = action === "remove" ? `delete from ${rel(r.name)}`
        : action === "change" ? `update ${rel(r.name)} set ${q(col)} = (jsonb_populate_record(null::${rel(r.name)}, ${lit(sample.json)})).${q(col)}`
          : `insert into ${rel(r.name)} select * from jsonb_populate_record(null::${rel(r.name)}, ${lit(sample.json)})`;
      const a = await this.as(person, sql);
      if (passed(a)) {
        out.leaked = [sample];
        out.leakEvidence = this.evidence(person, r, action, sql, a.error ? `The rules let it through; only a constraint stopped it: ${a.error.message}` : `${a.affected} rows were reached through the view.`);
      }
      return out;
    }

    const column = r.columns.find((c) => allowed.includes(c.name) && !c.generated && !c.pk && !rule.locked.includes(c.name))?.name ?? allowed[0];
    const statement = (row: Row) =>
      action === "add" ? this.insertOf(r, rule, row, allowed)
        : action === "change" ? `update ${rel(r.name)} set ${q(column ?? r.columns[0].name)} = ${q(column ?? r.columns[0].name)} where ctid = ${lit(row.id)}`
          : `delete from ${rel(r.name)} where ctid = ${lit(row.id)}`;
    const shown = (row: Row) => {
      const where = r.columns.filter((c) => c.pk).map((c) => `${q(c.name)} = ${lit(String(JSON.parse(row.json)[c.name]))}`).join(" and ");
      return where ? statement(row).replace(`ctid = ${lit(row.id)}`, where) : statement(row);
    };
    const unhit: Row[] = [];
    for (const row of [...inside.slice(0, WRITE_ROWS), ...outside.slice(0, WRITE_ROWS)]) {
      const a = allowed.length || action === "remove" ? await this.as(person, statement(row), open)
        : await this.as(person, action === "add" ? `insert into ${rel(r.name)} default values` : statement(row));
      const through = passed(a);
      if (a.error && !through && !refused(a.error)) out.odd = a.error;
      if (row.may[action] && !through) {
        out.blocked.push(row);
        out.lockEvidence ??= this.evidence(person, r, action, shown(row), a.error ? a.error.message : "0 rows were reached: the rules hide this row.", [], row);
      } else if (!row.may[action] && through) {
        out.leaked.push(row);
        out.leakEvidence ??= this.evidence(person, r, action, shown(row), a.error
          ? `The rules let it through; only a constraint stopped it: ${a.error.message}`
          : action === "add" ? "The row was accepted." : `The row was ${action === "change" ? "changed" : "deleted"}. (Undone here.)`, [], row);
      } else if (!row.may[action]) unhit.push(row);
    }
    if (action !== "add" && unhit.length && allowed.length) await this.blind(person, r, rule, action, unhit, out);
    return out;
  }

  /** A change or delete without a filter needs no right to read, so a row the person cannot see may still be reached. */
  private async blind(person: Person, r: Relation, rule: Rule, action: Action, unhit: Row[], out: Outcome) {
    const pk = r.columns.filter((c) => c.pk).map((c) => c.name);
    if (!pk.length) return;
    const allowed = await this.privileged(r, person.role, action);
    const taken = new Set([...pk, ...rule.locked, rule.flag ?? "", rule.link?.steps[0]?.column ?? rule.link?.owner ?? ""]);
    const col = r.columns.find((c) => allowed.includes(c.name) && !c.generated && !c.unique && !taken.has(c.name) && !r.fks.some((f) => f.column === c.name))?.name;
    if (action === "change" && !col) return;
    const keyOf = `(select jsonb_object_agg(k, to_jsonb(t) -> k) from unnest(array[${pk.map(lit).join(", ")}]) k)::text`;
    const sql = action === "remove" ? `delete from ${rel(r.name)}`
      : `update ${rel(r.name)} set ${q(col!)} = (jsonb_populate_record(null::${rel(r.name)}, ${lit(unhit[0].json)})).${q(col!)}`;
    let touched: Row[] = [];
    // Foreign keys would stop a delete that the access rules allow. They are off for this one try, unless the table has triggers of its own.
    const before = action === "remove" && !r.userTriggers ? ["set local session_replication_role = replica"] : [];
    const a = await this.as(person, sql, before, async () => {
      const { rows } = await this.db.query<{ k: string }>(action === "remove"
        ? `select ${keyOf} as k from ${rel(r.name)} t`
        : `select ${keyOf} as k from ${rel(r.name)} t where t.xmin::text = pg_current_xact_id()::xid::text`);
      const keys = new Set(rows.map((x) => x.k));
      touched = unhit.filter((x) => keys.has(x.pk) === (action === "change"));
    });
    if (a.error && !refused(a.error)) out.odd = a.error;
    if (!touched.length) return;
    out.leaked.push(...touched);
    out.leakEvidence ??= this.evidence(person, r, action, sql, `${touched.length} rows this person may not touch were reached by a request without a filter. (Undone here.)`);
  }

  /** Names the rules whose condition is true for the rows that got out. */
  private async openedBy(person: Person, r: Relation, action: Action, rows: Row[]): Promise<string> {
    const you = person.role === "visitor" ? "The public key reaches" : "Every account reaches";
    if (r.kind === "matview") return "A materialized view cannot have row rules. Whoever may read it reads all of it.";
    if (r.kind === "view" && r.invoker) return `The view follows the rules of ${joinWords(r.reads)}, and those let this person read the rows.`;
    if (r.kind === "view") return "The view runs with its owner's rights, so the rules on the tables behind it do not apply to it. Only the grant on the view decides who gets in.";
    if (!r.rls) return `Row level security is not switched on for this table. ${you} every row.`;
    const names: string[] = [];
    for (const p of this.rulesFor(r, person.role, action)) {
      const sql = action === "add" ? (p.check ?? p.using) : p.using;
      if (!sql) continue;
      await this.db.exec("begin");
      try {
        await this.db.query("select set_config('request.jwt.claims', $1, true)", [JSON.stringify(person.claims)]);
        const hit = await this.db.query(`select 1 from ${rel(r.name)} where ctid = any($1::tid[]) and (${sql}) limit 1`, [`{${rows.map((x) => `"${x.id}"`).join(",")}}`]);
        if (hit.rows.length) names.push(`"${p.name}" (condition: ${sql.replace(/^\((.*)\)$/s, "$1")})`);
      } catch {
        // A rule that cannot be evaluated here is left out of the explanation; the leak itself was seen.
      } finally {
        await this.db.exec("rollback");
      }
    }
    return names.length ? `${names.length > 1 ? "The rules" : "The rule"} ${joinWords(names)} ${names.length > 1 ? "let" : "lets"} it through.` : "The rules on this table let it through.";
  }

  private rulesFor(r: Relation, role: Role, action: Action) {
    return r.policies.filter((p) => p.permissive && (p.cmd === "ALL" || p.cmd === COMMANDS[action]) && (p.roles.includes("public") || p.roles.includes(dbRole(role))));
  }

  private async closedBy(person: Person, r: Relation, action: Action, odd: PgError | null): Promise<string> {
    if (odd) return `Postgres stopped the request with an error: ${odd.message}.`;
    if (!(await this.privileged(r, person.role, action)).length) return `The ${r.kind === "table" ? "table" : "view"} is not granted to ${person.role === "visitor" ? "visitors" : "signed-in people"} for this.`;
    if (r.kind !== "table") return "The view now follows the rules of the tables behind it, and they hide these rows.";
    if (!r.policies.length) return "Row level security is on and the table has no rule at all, so nobody gets in.";
    const rules = this.rulesFor(r, person.role, action);
    if (!rules.length) return `${NO_RULE}${WORDS[action]}.`;
    if (action !== "add" && action !== "read" && !this.rulesFor(r, person.role, "read").length) return "To change or delete a row through the data API a person must also be able to read it, and no rule allows that.";
    return `${rules.length > 1 ? "The rules" : "The rule"} ${joinWords(rules.map((p) => `"${p.name}"`))} ${rules.length > 1 ? "do" : "does"} not match these rows.`;
  }

  async run(): Promise<{ cells: Cell[]; extras: Extra[]; findings: Finding[] }> {
    const cells: Cell[] = [], extras: Extra[] = [], findings: Finding[] = [];
    const names = Object.keys(this.agreement.rules).filter((n) => this.schema.relations.some((r) => r.name === n));
    for (const name of names) {
      const r = this.schema.relations.find((x) => x.name === name)!;
      const rule = this.agreement.rules[name];
      const bits = { read: 1, change: 4, add: 8, remove: 16 };
      const actions = ACTIONS.filter((a) => r.kind === "table" || a === "read" || (r.kind === "view" && !r.invoker && r.updatable & bits[a]));
      const leaks: { role: Role; action: Action; person: Person; o: Outcome }[] = [];
      const locks: typeof leaks = [];
      const base = new Map<string, Set<string>>();

      for (const role of ROLES) {
        for (const action of actions) {
          const cell: Cell = { table: name, role, action, scope: rule.scopes[role][action], status: "kept", leaked: 0, blocked: 0, inside: 0, outside: 0, reason: "" };
          let odd: PgError | null = null;
          for (const person of this.people.filter((p) => p.role === role)) {
            const o = await this.tryAction(person, r, rule, action);
            base.set(`${person.label} ${action}`, new Set(o.leaked.map((x) => x.id)));
            cell.leaked += o.leaked.length; cell.blocked += o.blocked.length; cell.inside += o.inside; cell.outside += o.outside;
            odd ??= o.odd;
            if (o.leaked.length && !leaks.some((l) => l.action === action)) leaks.push({ role, action, person, o });
            if (o.blocked.length && !locks.some((l) => l.action === action)) locks.push({ role, action, person, o });
          }
          cell.status = this.statusOf(cell, rule, odd);
          if (cell.status === "unproven") {
            cell.reason = this.notes[name] ?? (odd ? `Postgres answered with an unexpected error: ${odd.message}`
              : cell.inside ? "No row in the sample is off limits here, so a leak could not show." : "No row in the sample is meant for this person, so the promise could not be tried.");
          }
          cells.push(cell);
        }
      }

      for (const kind of ["leak", "lockout"] as const) {
        const list = kind === "leak" ? leaks : locks;
        for (const role of ROLES) {
          const mine = list.filter((l) => l.role === role);
          if (!mine.length) continue;
          const first = mine[0];
          const whys = new Set<string>();
          for (const m of mine) whys.add(kind === "leak" ? await this.openedBy(m.person, r, m.action, m.o.leaked) : await this.closedBy(m.person, r, m.action, m.o.odd));
          findings.push({
            id: `${kind}-${role}-${name}`, table: name, role, kind, actions: mine.map((m) => m.action),
            title: title(kind, role, name, mine.map((m) => m.action), first.o),
            why: [...[...whys].filter((w) => !w.startsWith(NO_RULE)), ...noRule([...whys])].join(" "), personal: rule.personal, weight: weigh(kind, role, rule.personal, mine.length),
            evidence: (kind === "leak" ? first.o.leakEvidence : first.o.lockEvidence)!,
          });
        }
      }
      if (r.kind === "table") await this.special(r, rule, leaks.some((l) => l.action === "change"), base, extras, findings);
    }
    this.settleViews(cells, findings);
    findings.sort((a, b) => b.weight - a.weight);
    return { cells, extras, findings };
  }

  /** A view that follows its tables leaks for one of two reasons: a table behind it leaks, or the agreement gives the table and not the view. */
  private settleViews(cells: Cell[], findings: Finding[]) {
    for (const f of findings.filter((x) => x.kind === "leak")) {
      const view = this.schema.relations.find((r) => r.name === f.table)!;
      if (view.kind !== "view" || !view.invoker) continue;
      const open = view.reads.filter((t) => cells.some((c) => c.table === t && c.role === f.role && c.action === "read" && c.leaked));
      if (open.length) f.why += ` They let too much through. Repair ${joinWords(open)} first.`;
      else {
        f.clash = true;
        f.why += " The agreement contradicts itself: allow it here too, or change or drop the view.";
      }
    }
  }

  private statusOf(c: Cell, rule: Rule, odd: PgError | null): Status {
    if (c.leaked && c.blocked) return "both";
    if (c.leaked) return "leak";
    if (c.blocked) return "lockout";
    if (odd) return "unproven";
    if (c.scope !== "none" && !c.inside) return "unproven";
    if (!granted(rule, c.role, c.action).includes("all") && !c.outside) return "unproven";
    return "kept";
  }

  /** Tries that one row and one action do not show: a protected column, a row handed to somebody else, a self-written account detail. */
  private async special(r: Relation, rule: Rule, changeLeaks: boolean, base: Map<string, Set<string>>, extras: Extra[], findings: Finding[]) {
    const may = (role: Role, a: Action) => granted(rule, role, a);
    const mark = this.agreement.staff;
    const add = (role: Role, kind: Extra["kind"], label: string, evidence: Evidence | null, heading: string, why: string, silent = false) => {
      extras.push({ table: r.name, role, kind, label, status: evidence ? "leak" : "kept", reason: "" });
      if (evidence && !silent) findings.push({ id: `${kind}-${role}-${r.name}-${label}`, table: r.name, role, kind: "leak", actions: ["change"], title: heading, why, personal: rule.personal, weight: weigh("leak", role, rule.personal, 1), evidence });
    };

    for (const column of rule.locked) {
      const c = r.columns.find((x) => x.name === column)!;
      const isMark = mark.kind === "column" && mark.table === r.name && mark.column === column;
      for (const role of ["visitor", "educator"] as const) {
        if (!rule.scopes[role].change.match(/own|all|flagged/) && !rule.scopes[role].add.match(/own|all|flagged/)) continue;
        let found: Evidence | null = null;
        let tried = false;
        for (const person of this.people.filter((p) => p.role === role)) {
          if (found) break;
          const all = await this.rowsFor(r, rule, person);
          const now = (x: Row) => JSON.parse(x.json)[column];
          for (const action of ["change", "add"] as const) {
            const own = all.find((x) => x.may[action] && (!isMark || String(now(x)) !== (mark as { value: string }).value));
            if (!own || found) continue;
            tried = true;
            const other = all.map(now).find((v) => v !== null && v !== now(own));
            const value = isMark ? (mark as { value: string }).value : String(other ?? (c.type === "boolean" ? !now(own) : /int|numeric/.test(c.type) ? Number(now(own) ?? 0) + 1 : "changed"));
            const set = `update ${rel(r.name)} set ${q(column)} = ${lit(value)}`;
            const sql = action === "change" ? `${set} where ctid = ${lit(own.id)}` : this.insertOf(r, rule, own, await this.privileged(r, role, "add"), { [column]: value });
            const a = await this.as(person, sql);
            if (!passed(a) || a.error?.code === "23514") continue;
            const key = r.columns.filter((x) => x.pk).map((x) => `${q(x.name)} = ${lit(String(JSON.parse(own.json)[x.name]))}`).join(" and ");
            const reach = isMark && action === "change" ? await this.reachAs(person, sql) : "";
            found = this.evidence(person, r, action, action === "change" && key ? `${set} where ${key}` : sql,
              `${column} is now ${value}.${reach}`, [], own);
          }
        }
        if (!tried) continue;
        add(role, "locked", `set ${column}`, found, `${WHO[role]} can set ${column} on their own row in ${r.name}${isMark ? " and so become staff" : ""}`,
          "The rule on this table says which row a person may write, not which column. Row level security cannot protect a single column.");
      }
    }

    const first = rule.link?.steps[0]?.column ?? rule.link?.owner;
    if (first && may("educator", "change").join() === "own" && !r.columns.find((c) => c.name === first)?.pk) {
      let found: Evidence | null = null;
      let tried = false;
      for (const person of this.people.filter((p) => p.role === "educator")) {
        const all = await this.rowsFor(r, rule, person);
        const own = all.find((x) => x.may.change), other = all.find((x) => !x.may.change && JSON.parse(x.json)[first] !== null);
        if (!own || !other || found) continue;
        tried = true;
        const set = `update ${rel(r.name)} set ${q(first)} = ${lit(String(JSON.parse(other.json)[first]))}`;
        const a = await this.as(person, `${set} where ctid = ${lit(own.id)}`);
        const key = r.columns.filter((x) => x.pk).map((x) => `${q(x.name)} = ${lit(String(JSON.parse(own.json)[x.name]))}`).join(" and ");
        if (passed(a)) found = this.evidence(person, r, "change", `${set} where ${key || `ctid = ${lit(own.id)}`}`, "The row now belongs to somebody else. (Undone here.)", [], own);
      }
      if (tried) add("educator", "move", `hand a row over by ${first}`, found, `${WHO.educator} can put a row of ${r.name} under somebody else's name`, `The rule checks who owned the row before the change, not who owns it after (${first}).`, changeLeaks);
    }

    if (Object.keys(this.schema.metadata).length) {
      const got: { action: Action; person: Person; o: Outcome }[] = [];
      for (const person of this.people.filter((p) => p.role === "educator")) {
        const forged = { ...person, claims: { ...person.claims, user_metadata: { ...(person.claims.user_metadata as object), ...this.schema.metadata } } };
        for (const action of ACTIONS) {
          const o = await this.tryAction(forged, r, rule, action);
          const before = base.get(`${person.label} ${action}`)!;
          const fresh = o.leaked.filter((x) => !before.has(x.id));
          if (fresh.length && !got.some((g) => g.action === action)) got.push({ action, person: forged, o: { ...o, leaked: fresh } });
        }
      }
      const words = joinWords(got.map((g) => WORDS[g.action]));
      const keys = Object.entries(this.schema.metadata).map(([k, v]) => `${k} = ${v}`).join(", ");
      add("educator", "forged", `write ${keys} into their own account`, got[0]?.o.leakEvidence ?? null,
        `${WHO.educator} who writes ${keys} into their own account can ${words} other rows in ${r.name}`,
        "A rule reads user_metadata. Each person can write that part of their own account, so it proves nothing about them.");
    }
  }

  /** After the person made themselves staff: which table gives them most that they did not see before? */
  private async reachAs(person: Person, promote: string): Promise<string> {
    let best = { table: "", now: 0, more: 0, total: 0 };
    for (const r of this.schema.relations.filter((x) => x.kind === "table")) {
      const seen = async (before: string[]) => {
        await this.db.exec("begin");
        try {
          await this.db.query("select set_config('request.jwt.claims', $1, true)", [JSON.stringify(person.claims)]);
          await this.db.exec(`set local role ${dbRole(person.role)}`);
          for (const b of before) await this.db.exec(b);
          return (await this.db.query<{ n: number }>(`select count(*)::int as n from ${rel(r.name)}`)).rows[0].n;
        } catch {
          return 0;
        } finally {
          await this.db.exec("rollback");
        }
      };
      const was = await seen([]), now = await seen([promote]);
      const total = (await this.db.query<{ n: number }>(`select count(*)::int as n from ${rel(r.name)}`)).rows[0].n;
      if (now - was > best.more) best = { table: r.name, now, more: now - was, total };
    }
    return best.more ? ` With it this person reads ${best.now} of ${best.total} rows in ${best.table}, ${best.more} more than before.` : "";
  }
}

export const WHO: Record<Role, string> = { visitor: "Anyone on the internet", educator: "Any signed-in educator", staff: "Staff" };

function weigh(kind: "leak" | "lockout", role: Role, personal: boolean, actions: number): number {
  const reach = kind === "leak" ? { visitor: 1000, educator: 500, staff: 200 } : { visitor: 150, educator: 140, staff: 100 };
  return reach[role] + (kind === "leak" && personal ? 200 : 0) + actions * 10;
}

function title(kind: "leak" | "lockout", role: Role, table: string, actions: Action[], o: Outcome): string {
  const words = joinWords(actions.map((a) => WORDS[a]));
  if (kind === "lockout") {
    const who = { visitor: "Visitors", educator: "Educators", staff: "Staff" }[role];
    return `${who} cannot ${joinWords(actions.map((a) => WORDS[a]), "or")} rows in ${table} that the agreement gives them`;
  }
  if (role === "visitor") {
    const some = actions[0] === "read" ? ` It took one request without signing in to read ${o.leaked.length} of ${o.inside + o.outside} rows.` : "";
    return `${WHO.visitor} can ${words} rows in ${table}.${some}`;
  }
  return `${WHO[role]} can ${words} rows in ${table} that are not theirs`;
}
