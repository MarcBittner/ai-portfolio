import type { PGlite } from "@electric-sql/pglite";
import { ACTIONS, ROLES } from "./types";
import type { Action, Agreement, Column, ForeignKey, OpenQuestion, OwnerLink, Policy, Relation, Rule, Schema, Scope, StaffMark } from "./types";

export const q = (name: string) => `"${name.replace(/"/g, '""')}"`;
export const lit = (value: string) => `'${value.replace(/'/g, "''")}'`;
export const rel = (table: string) => `public.${q(table)}`;

/** String literals of a check constraint or a rule, in order. */
const literals = (sql: string) => [...sql.matchAll(/'((?:[^']|'')*)'/g)].map((m) => m[1].replace(/''/g, "'"));

export async function inspect(db: PGlite): Promise<Schema> {
  const rows = async <T>(sql: string) => (await db.query<T>(sql)).rows;
  const rels = await rows<{ oid: number; name: string; kind: string; rls: boolean; invoker: boolean; updatable: number; triggers: boolean }>(`
    select c.oid::int as oid, c.relname as name, c.relkind::text as kind, c.relrowsecurity as rls,
      coalesce((select option_value::boolean from pg_options_to_table(c.reloptions) where option_name = 'security_invoker'), false) as invoker,
      pg_relation_is_updatable(c.oid, false)::int as updatable,
      exists (select 1 from pg_trigger t where t.tgrelid = c.oid and not t.tgisinternal) as triggers
    from pg_class c join pg_namespace n on n.oid = c.relnamespace
    where n.nspname = 'public' and c.relkind in ('r','p','v','m') and not c.relispartition order by c.oid`);
  const cols = await rows<Column & { oid: number }>(`
    select a.attrelid::int as oid, a.attname as name, format_type(a.atttypid, a.atttypmod) as type, a.attnotnull as "notNull",
      pg_get_expr(d.adbin, d.adrelid) as default, (a.attgenerated <> '' or a.attidentity = 'a') as generated,
      exists (select 1 from pg_index i where i.indrelid = a.attrelid and i.indisprimary and a.attnum = any(i.indkey)) as pk,
      exists (select 1 from pg_index i where i.indrelid = a.attrelid and i.indisunique and a.attnum = any(i.indkey)) as unique,
      array(select pg_get_constraintdef(k.oid) from pg_constraint k where k.conrelid = a.attrelid and k.contype = 'c' and a.attnum = any(k.conkey)) as checks,
      array(select e.enumlabel::text from pg_enum e where e.enumtypid = a.atttypid order by e.enumsortorder) as "enumLabels"
    from pg_attribute a join pg_class c on c.oid = a.attrelid left join pg_attrdef d on d.adrelid = a.attrelid and d.adnum = a.attnum
    where c.relnamespace = 'public'::regnamespace and a.attnum > 0 and not a.attisdropped order by a.attrelid, a.attnum`);
  const fks = await rows<ForeignKey & { oid: number }>(`
    select k.conrelid::int as oid, a.attname as column, n.nspname as schema, r.relname as table, f.attname as key
    from pg_constraint k join pg_class r on r.oid = k.confrelid join pg_namespace n on n.oid = r.relnamespace
      join pg_attribute a on a.attrelid = k.conrelid and a.attnum = k.conkey[1]
      join pg_attribute f on f.attrelid = k.confrelid and f.attnum = k.confkey[1]
    where k.contype = 'f' and cardinality(k.conkey) = 1 and k.connamespace = 'public'::regnamespace order by k.oid`);
  const policies = await rows<Policy & { table: string }>(`
    select tablename as table, policyname as name, permissive = 'PERMISSIVE' as permissive, roles::text[] as roles, cmd, qual as using, with_check as check
    from pg_policies where schemaname = 'public' order by tablename, policyname`);
  const reads = await rows<{ oid: number; name: string }>(`
    select distinct r.ev_class::int as oid, c.relname as name from pg_rewrite r
      join pg_depend d on d.classid = 'pg_rewrite'::regclass and d.objid = r.oid and d.refclassid = 'pg_class'::regclass
      join pg_class c on c.oid = d.refobjid where c.relnamespace = 'public'::regnamespace and c.oid <> r.ev_class order by 2`);
  const functions = await rows<{ sig: string; definer: boolean; open: string; src: string }>(`
    select p.oid::regprocedure::text as sig, p.prosecdef and p.prorettype <> 'trigger'::regtype as definer, p.prosrc as src,
      case when has_function_privilege('anon', p.oid, 'execute') then 'anyone, signed in or not,'
           when has_function_privilege('authenticated', p.oid, 'execute') then 'any signed-in person' else '' end as open
    from pg_proc p where p.pronamespace = 'public'::regnamespace and p.prokind = 'f'
      and not exists (select 1 from pg_depend d where d.objid = p.oid and d.deptype = 'e') order by 1`);
  const buckets = await rows<{ id: string }>(`select id from storage.buckets where public order by id`);
  const fileRules = await rows<{ name: string }>(`select policyname as name from pg_policies where schemaname = 'storage' order by 1`);

  const questions: OpenQuestion[] = [
    ...functions.filter((f) => f.definer && f.open).map((f) => ({
      id: `function ${f.sig}`,
      title: `Read the function ${f.sig}`,
      why: `It runs with its owner's rights, so table rules do not hold it, and ${f.open} may call it. The check cannot know what it is meant to give out.`,
    })),
    ...buckets.map((b) => ({
      id: `bucket ${b.id}`,
      title: `Look through the file bucket ${b.id}`,
      why: "It is public: whoever has or guesses a file's address can open it. Nothing about a person may be in it.",
    })),
    ...(fileRules.length ? [{
      id: "file rules", title: "Try the file rules by hand",
      why: `The migration sets ${fileRules.length} rule${fileRules.length > 1 ? "s" : ""} on stored files. This check tries tables and views, not files.`,
    }] : []),
  ];

  // Anything a rule reads from user_metadata can be written by the person it describes.
  const metadata: Record<string, string> = {};
  const texts = [...policies.flatMap((p) => [p.using, p.check]), ...functions.map((f) => f.src)];
  for (const t of texts) {
    for (const m of (t ?? "").matchAll(/user_meta_?data'?[^']{0,20}'([^']+)'(?:::text)?([^;]{0,60})/g)) {
      if (!metadata[m[1]]) metadata[m[1]] = literals(m[2])[0] ?? "true";
    }
  }

  const kinds = { r: "table", p: "table", v: "view", m: "matview" } as const;
  return {
    questions, metadata,
    relations: rels.map((r) => ({
      name: r.name, kind: kinds[r.kind as keyof typeof kinds], rls: r.rls, invoker: r.invoker, updatable: r.updatable, userTriggers: r.triggers,
      columns: cols.filter((c) => c.oid === r.oid).map(({ oid: _, ...c }) => c),
      fks: fks.filter((f) => f.oid === r.oid).map(({ oid: _, ...f }) => f),
      policies: policies.filter((p) => p.table === r.name).map(({ table: _, ...p }) => p),
      reads: reads.filter((x) => x.oid === r.oid).map((x) => x.name),
    })),
  };
}

/** Columns that hold a user's id: they point at auth.users, or at a table whose key is the user's id. */
function userColumns(s: Schema, r: Relation): string[] {
  const keyIsUser = (table: string, key: string) =>
    !!s.relations.find((x) => x.name === table)?.fks.some((f) => f.column === key && f.schema === "auth" && f.table === "users");
  const byKey = r.fks.filter((f) => (f.schema === "auth" && f.table === "users") || (f.schema === "public" && keyIsUser(f.table, f.key)));
  const named = r.columns.filter((c) => c.type === "uuid" && /^(user_id|owner_id|created_by|author_id|educator_id|teacher_id)$/.test(c.name));
  return [...new Set([...byKey.map((f) => f.column), ...named.filter((c) => !r.fks.some((f) => f.column === c.name)).map((c) => c.name)])];
}

/** Ways a row can belong to a person, nearest first. */
export function ownerLinks(s: Schema, table: string, depth = 0, seen: string[] = []): OwnerLink[] {
  const r = s.relations.find((x) => x.name === table);
  if (!r || depth > 4 || seen.includes(table)) return [];
  const path = [...seen, table];
  if (r.kind !== "table") {
    const has = (c: string) => r.columns.some((x) => x.name === c);
    const through = r.reads.flatMap((t) => {
      const own = ownerLinks(s, t, depth + 1, path);
      const key = s.relations.find((x) => x.name === t)?.columns.find((c) => c.pk)?.name;
      const renamed = key && own[0] && t.endsWith("s")
        ? [`${t.replace(/ies$/, "y").replace(/(ss|sh|ch|x)es$/, "$1").replace(/s$/, "")}_${key}`].filter(has).map((column) => ({ steps: [{ column, table: t, key }, ...own[0].steps], owner: own[0].owner }))
        : [];
      return [...own.filter((l) => has(l.steps[0]?.column ?? l.owner)), ...renamed];
    });
    return unique(through);
  }
  const direct = userColumns(s, r).map((owner) => ({ steps: [], owner }));
  const members = (target: string, key: string, column: string): OwnerLink[] =>
    s.relations.filter((m) => m.kind === "table" && m.name !== table).flatMap((m) =>
      m.fks.filter((f) => f.schema === "public" && f.table === target && f.key === key).flatMap((f) =>
        userColumns(s, m).filter((u) => u !== f.column && m.columns.some((c) => c.name === u && c.pk || c.name === u && /user|member|educator|teacher/.test(u)))
          .map((owner) => ({ steps: [{ column, table: m.name, key: f.column }], owner }))));
  const parents = r.fks.filter((f) => f.schema === "public" && f.table !== table && !direct.some((d) => d.owner === f.column)).flatMap((f) => [
    ...ownerLinks(s, f.table, depth + 1, path).slice(0, 2).map((l) => ({ steps: [{ column: f.column, table: f.table, key: f.key }, ...l.steps], owner: l.owner })),
    ...members(f.table, f.key, f.column),
  ]);
  const key = r.columns.find((c) => c.pk)?.name;
  const self = depth === 0 && !direct.length && key ? members(table, key, key) : [];
  return unique([...direct, ...self, ...parents]).sort((a, b) => a.steps.length - b.steps.length).slice(0, 6);
}
const unique = (links: OwnerLink[]) => [...new Map(links.map((l) => [JSON.stringify(l), l])).values()];

export function staffMarks(s: Schema): StaffMark[] {
  const found: StaffMark[] = [];
  const texts = s.relations.flatMap((r) => r.policies.flatMap((p) => [p.using ?? "", p.check ?? ""]));
  for (const r of s.relations.filter((x) => x.kind === "table")) {
    const key = userColumns(s, r).find((c) => r.columns.some((x) => x.name === c && x.unique));
    const column = r.columns.find((c) => /^(is_(staff|admin)|(user_|account_)?(role|type))$/.test(c.name));
    if (!key || !column) continue;
    const said = [...column.enumLabels, ...column.checks.flatMap(literals), ...texts.flatMap(literals)];
    const value = column.type === "boolean" ? "true" : (said.find((v) => /staff|admin/i.test(v)) ?? "staff");
    found.push({ kind: "column", table: r.name, key, column: column.name, value });
  }
  const claim = texts.map((t) => /app_metadata'?[^']{0,20}'([^']+)'(?:::text)?[^']{0,20}'([^']+)'/.exec(t)).find(Boolean);
  found.push({ kind: "claim", key: claim?.[1] ?? "role", value: claim?.[2] ?? "staff" });
  return claim ? found.reverse() : found;
}

export const flagColumns = (r: Relation) => r.columns.filter((c) => c.type === "boolean").map((c) => c.name);

/** A strict first guess: strangers get nothing, people get their own rows, staff read. A person has to confirm it. */
export function guessRule(s: Schema, r: Relation): Rule {
  const link = ownerLinks(s, r.name)[0] ?? null;
  const flag = flagColumns(r).find((c) => /publi|visible|active/.test(c)) ?? null;
  const own: Scope = link ? "own" : "none";
  const isTable = r.kind === "table";
  const row = (read: Scope, write: Scope): Record<Action, Scope> =>
    Object.fromEntries(ACTIONS.map((a) => [a, a === "read" ? read : isTable ? write : "none"])) as Record<Action, Scope>;
  const scopes: Rule["scopes"] = { visitor: row(flag ? "flagged" : "none", "none"), educator: row(own, own), staff: row("all", "none") };
  // A group belongs to its members, and a new group has none yet: no rule on the group itself can allow adding one.
  if (r.columns.some((c) => c.pk && c.name === link?.steps[0]?.column)) scopes.educator.add = "none";
  const person = r.columns.some((c) => /name|email|phone|birth|address|note|student|learner|grade|score/.test(c.name));
  return {
    scopes, link, flag, locked: [], personal: person && !flag,
  };
}

/** Keeps what was agreed for relations that still exist, and guesses the rest. */
export function fitAgreement(s: Schema, old: Agreement | null): { agreement: Agreement; guessed: string[] } {
  const guessed: string[] = [];
  const rules: Agreement["rules"] = {};
  const order = Object.keys(old?.rules ?? {});
  const place = (r: Relation) => (order.includes(r.name) ? order.indexOf(r.name) : order.length);
  for (const r of [...s.relations].sort((a, b) => place(a) - place(b))) {
    const kept = old?.rules[r.name];
    const has = (c: string) => r.columns.some((x) => x.name === c);
    const linkOk = !kept?.link || ownerLinks(s, r.name).some((l) => JSON.stringify(l) === JSON.stringify(kept.link));
    if (kept && linkOk && (!kept.flag || has(kept.flag))) rules[r.name] = { ...kept, locked: kept.locked.filter(has) };
    else { rules[r.name] = guessRule(s, r); guessed.push(r.name); }
  }
  const marks = staffMarks(s);
  const mark = old?.staff;
  const markOk = mark && (mark.kind === "claim" || s.relations.some((r) => r.name === mark.table && r.columns.some((c) => c.name === mark.column)));
  const staff = markOk ? mark : marks[0];
  if (staff.kind === "column" && rules[staff.table] && !rules[staff.table].locked.includes(staff.column)) {
    rules[staff.table] = { ...rules[staff.table], locked: [...rules[staff.table].locked, staff.column] };
  }
  return { agreement: { rules, staff, confirmed: !!old?.confirmed && !guessed.length && !!markOk }, guessed };
}

/** What a role holds in total: a signed-in person also has what a visitor has, staff also what a signed-in person has. */
export function granted(rule: Rule, role: (typeof ROLES)[number], action: Action): Scope[] {
  return [...new Set(ROLES.slice(0, ROLES.indexOf(role) + 1).map((r) => rule.scopes[r][action]))].filter((s) => s !== "none");
}

export function describeLink(link: OwnerLink | null): string {
  if (!link) return "no owner column";
  return [...link.steps.map((s) => `${s.column} > ${s.table}`), link.owner].join(" > ");
}
