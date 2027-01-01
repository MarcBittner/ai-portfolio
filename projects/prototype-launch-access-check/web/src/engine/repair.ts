import { granted, q, rel } from "./inspect";
import { ACTIONS, ROLES } from "./types";
import type { Action, Agreement, OwnerLink, Report, Role, Rule, Schema, Scope } from "./types";

export interface Repair { sql: string; changed: { table: string; what: string }[]; left: string[] }

const CMD = { read: "select", add: "insert", change: "update", remove: "delete" } as const;
const WORD = { read: "read", add: "add", change: "change", remove: "delete" } as const;
const PEOPLE = { visitor: "Visitors", educator: "Signed-in people", staff: "Staff" } as const;
const text = (v: string) => `'${v.replace(/'/g, "''")}'`;

/** What the dashboard's warning asks for, and nothing more. */
export function quickFix(s: Schema): string {
  const off = s.relations.filter((r) => r.kind === "table" && !r.rls);
  return off.length
    ? `-- The quick fix: switch row level security on wherever it is off.\n${off.map((r) => `alter table ${rel(r.name)} enable row level security;`).join("\n")}\n`
    : "-- Row level security is already on for every table, so the quick fix has nothing to do.\n";
}

const brokenTables = (report: Report) =>
  new Set([...report.cells, ...report.extras].filter((c) => c.status !== "kept" && c.status !== "unproven").map((c) => c.table));

/** Writes the access rules of every table with a broken promise again, from the agreement. Tables that keep their promises stay as they are. */
export function writeRepair(s: Schema, a: Agreement, report: Report): Repair {
  const broken = brokenTables(report);
  const targets = Object.keys(a.rules).map((n) => s.relations.find((r) => r.name === n)!).filter((r) => r && broken.has(r.name));
  const helpers = new Map<string, string>();
  const body: string[] = [];
  const changed: Repair["changed"] = [];

  const owns = (steps: OwnerLink["steps"], owner: string): string => {
    const [step, ...rest] = steps;
    const name = `owns_${step.table}_by_${step.key}`.slice(0, 50);
    const inner = rest.length ? `${owns(rest, owner)}(x.${q(rest[0].column)})` : `x.${q(owner)} = (select auth.uid())`;
    const key = `${name}:${owner}:${rest.map((r) => r.column).join()}`;
    if (!helpers.has(key)) {
      const clash = [...helpers.keys()].filter((k) => k.startsWith(`${name}:`)).length;
      const fn = `private.${q(clash ? `${name}_${clash + 1}` : name)}`;
      const type = s.relations.find((r) => r.name === step.table)!.columns.find((c) => c.name === step.key)!.type;
      helpers.set(key, `${fn}|create or replace function ${fn}(row_key ${type}) returns boolean\n  language sql stable security definer set search_path = '' as $$\n  select exists (select 1 from ${rel(step.table)} x where x.${q(step.key)} = row_key and ${inner})\n$$;`);
    }
    return helpers.get(key)!.split("|")[0];
  };
  const isStaff = () => {
    const m = a.staff;
    if (!helpers.has("staff")) {
      const test = m.kind === "column"
        ? `exists (select 1 from ${rel(m.table)} x where x.${q(m.key)} = (select auth.uid()) and x.${q(m.column)}::text = ${text(m.value)})`
        : `coalesce((select auth.jwt()) -> 'app_metadata' ->> ${text(m.key)} = ${text(m.value)}, false)`;
      helpers.set("staff", `private.is_staff|create or replace function private.is_staff() returns boolean\n  language sql stable security definer set search_path = '' as $$\n  select ${test}\n$$;`);
    }
    return "(select private.is_staff())";
  };
  const test = (rule: Rule, scope: Scope): string => {
    if (scope === "all") return "true";
    if (scope === "flagged") return rule.flag ? q(rule.flag) : "false";
    if (!rule.link) return "false";
    return rule.link.steps.length ? `${owns(rule.link.steps, rule.link.owner)}(${q(rule.link.steps[0].column)})` : `(select auth.uid()) = ${q(rule.link.owner)}`;
  };
  const scopeWords = (rule: Rule, scope: Scope) => ({ all: "every row", flagged: `rows marked ${rule.flag}`, own: "own rows", none: "" })[scope];

  for (const r of targets) {
    const rule = a.rules[r.name];
    const lines: string[] = [];
    const roles = (action: Action) => (rule.scopes.visitor[action] !== "none" ? "anon, authenticated" : granted(rule, "staff", action).length ? "authenticated" : "");
    const grants = (actions: readonly Action[]) => {
      lines.push(`revoke all on ${rel(r.name)} from anon, authenticated;`);
      for (const action of actions) if (roles(action)) lines.push(`grant ${CMD[action]} on ${rel(r.name)} to ${roles(action)};`);
    };
    if (r.kind !== "table") {
      if (r.kind === "view") lines.push(`alter view ${rel(r.name)} set (security_invoker = true);`);
      grants(r.kind === "view" ? ["read"] : []);
      changed.push({ table: r.name, what: r.kind === "view" ? "The view now asks the rules of the tables behind it." : "Nobody reads the materialized view through the data API. It cannot tell people apart." });
      body.push(`-- ${r.name}\n${lines.join("\n")}`);
      continue;
    }
    lines.push(`alter table ${rel(r.name)} enable row level security;`);
    for (const p of r.policies) lines.push(`drop policy if exists ${q(p.name)} on ${rel(r.name)};`);
    grants(ACTIONS);
    if (r.columns.some((c) => c.default?.startsWith("nextval(")) && roles("add")) {
      lines.push(`do $$ begin execute format('grant usage on sequence %s to ${roles("add")}', pg_get_serial_sequence(${text(rel(r.name))}, ${text(r.columns.find((c) => c.default?.startsWith("nextval("))!.name)})); exception when null_value_not_allowed or syntax_error then null; end $$;`);
    }
    let made = 0;
    for (const action of ACTIONS) {
      const held: Scope[] = [];
      for (const role of ROLES) {
        const scope = rule.scopes[role][action];
        if (scope === "none" || held.includes(scope) || held.includes("all")) continue;
        held.push(scope);
        const t = test(rule, scope);
        const cond = role === "staff" ? (t === "true" ? isStaff() : `${isStaff()} and ${t}`) : t;
        const clause = action === "add" ? `with check (${cond})` : action === "change" ? `using (${cond}) with check (${cond})` : `using (${cond})`;
        lines.push(`create policy ${q(`${PEOPLE[role]} ${WORD[action]} ${scopeWords(rule, scope)}`)} on ${rel(r.name)}\n  for ${CMD[action]} to ${role === "visitor" ? "anon, authenticated" : "authenticated"} ${clause};`);
        made++;
      }
    }
    const writes = (role: Role) => granted(rule, role, "change").length + granted(rule, role, "add").length > 0;
    const guard = rule.locked.length > 0 && (writes("educator") || writes("visitor"));
    if (guard) {
      const fn = `private.${q(`guard_${r.name}`.slice(0, 60))}`;
      const staffMay = rule.scopes.staff.change === "all" ? `${isStaff()}` : "false";
      const cols = rule.locked.map((c) => ({ c: q(c), d: r.columns.find((x) => x.name === c)?.default ?? "null" }));
      lines.push(`create or replace function ${fn}() returns trigger language plpgsql set search_path = '' as $$
begin
  if current_user not in ('anon', 'authenticated') or ${staffMay} then return new; end if;
  if tg_op = 'INSERT' and (${cols.map((x) => `new.${x.c} is distinct from ${x.d}`).join(" or ")})
    or tg_op = 'UPDATE' and (${cols.map((x) => `to_jsonb(new) -> ${text(x.c.slice(1, -1))} is distinct from to_jsonb(old) -> ${text(x.c.slice(1, -1))}`).join(" or ")}) then
    raise exception 'Only staff may set ${rule.locked.join(", ").replace(/'/g, "''")}' using errcode = '42501';
  end if;
  return new;
end $$;
drop trigger if exists guard_columns on ${rel(r.name)};
create trigger guard_columns before insert or update on ${rel(r.name)} for each row execute function ${fn}();`);
    }
    changed.push({
      table: r.name,
      what: [r.rls ? "" : "Row level security on.", r.policies.length ? `${r.policies.length} old rule${r.policies.length > 1 ? "s" : ""} out, ${made} new in.` : `${made} new rule${made === 1 ? "" : "s"}.`,
        guard ? `A trigger keeps ${rule.locked.join(", ")} for staff.` : ""].filter(Boolean).join(" "),
    });
    body.push(`-- ${r.name}\n${lines.join("\n")}`);
  }

  const fns = [...helpers.values()].map((h) => h.slice(h.indexOf("|") + 1));
  const head = fns.length
    ? `-- Helpers live in a schema the data API does not serve. They look up ownership with their own rights,\n-- so a rule on one table does not depend on the rules of another.\ncreate schema if not exists private;\nrevoke all on schema private from public;\ngrant usage on schema private to anon, authenticated;\n\n${fns.join("\n\n")}\n\n`
    : "";
  return {
    sql: body.length ? `-- Access repair, written from the agreement. Try it on a copy before production.\nbegin;\n\n${head}${body.join("\n\n")}\n\ncommit;\n` : "-- Every promise that was tried is kept. There is nothing to repair.\n",
    changed, left: Object.keys(a.rules).filter((n) => !broken.has(n)),
  };
}
