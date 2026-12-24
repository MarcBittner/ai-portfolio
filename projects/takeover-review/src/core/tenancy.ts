import type { Pg } from "./load.ts";
import type { OwnerChoice } from "./types.ts";

export interface Column {
  name: string; type: string; base: string; notNull: boolean; hasDefault: boolean; always: boolean; generated: boolean;
  labels: string[] | null; domainChecks: { name: string; def: string }[] | null;
}
export interface Link { name: string | null; cols: string[]; to: string; toCols: string[]; deferrable: boolean }
export interface Policy { name: string; cmd: "r" | "a" | "w" | "d" | "*"; permissive: boolean; roles: string[]; using: string | null; check: string | null }
export interface Table {
  name: string; sql: string; kind: "table" | "view" | "matview"; rls: boolean; invoker: boolean; updatable: number;
  columns: Column[]; key: string[]; uniques: { name: string; cols: string[] }[];
  checks: { name: string; cols: string[]; def: string }[]; links: Link[]; policies: Policy[]; reads: string[];
}
export interface Func {
  name: string; sql: string; signature: string; args: { name: string; type: string }[]; volatile: boolean; definer: boolean; body: string;
}
export interface Catalog { tables: Map<string, Table>; functions: Func[] }

const MINE = `n.nspname not in ('pg_catalog', 'information_schema', 'extensions', 'pg_toast')
  and not exists (select 1 from pg_depend d where d.objid = o.oid and d.deptype = 'e')`;
const SHOWN = (name: string) => `case n.nspname when 'public' then '' else n.nspname || '.' end || ${name}`;
const QUOTED = (name: string) => `case n.nspname when 'public' then '' else quote_ident(n.nspname) || '.' end || quote_ident(${name})`;
const COLUMN_NAMES = (oid: string, nums: string) =>
  `(select json_agg(a.attname order by k.pos) from unnest(${nums}) with ordinality k(num, pos)
    join pg_attribute a on a.attrelid = ${oid} and a.attnum = k.num)`;

export async function readCatalog(pg: Pg): Promise<Catalog> {
  const tables = await pg.json<Table>(`
    select ${SHOWN("o.relname")} as name, ${QUOTED("o.relname")} as sql,
      case o.relkind when 'v' then 'view' when 'm' then 'matview' else 'table' end as kind, o.relrowsecurity as rls,
      coalesce(o.reloptions::text ~* 'security_invoker=(true|on|1|yes)', false) as invoker,
      pg_relation_is_updatable(o.oid, false) as updatable,
      (select json_agg(json_build_object('name', a.attname, 'type', format_type(a.atttypid, a.atttypmod),
          'base', case when t.typtype = 'd' then format_type(t.typbasetype, t.typtypmod) else format_type(a.atttypid, a.atttypmod) end,
          'notNull', a.attnotnull or t.typnotnull, 'hasDefault', a.atthasdef or a.attidentity <> '',
          'always', a.attidentity = 'a', 'generated', a.attgenerated <> '',
          'labels', (select json_agg(e.enumlabel order by e.enumsortorder) from pg_enum e where e.enumtypid in (t.oid, t.typbasetype)),
          'domainChecks', (select json_agg(json_build_object('name', c.conname, 'def', pg_get_constraintdef(c.oid)))
             from pg_constraint c where c.contypid = t.oid and c.contype = 'c')) order by a.attnum)
        from pg_attribute a join pg_type t on t.oid = a.atttypid where a.attrelid = o.oid and a.attnum > 0 and not a.attisdropped) as columns,
      coalesce((select ${COLUMN_NAMES("i.indrelid", "i.indkey::int2[]")} from pg_index i where i.indrelid = o.oid and i.indisprimary), '[]') as key,
      coalesce((select json_agg(json_build_object('name', ic.relname, 'cols', coalesce(${COLUMN_NAMES("i.indrelid", "i.indkey::int2[]")}, '[]')))
        from pg_index i join pg_class ic on ic.oid = i.indexrelid where i.indrelid = o.oid and i.indisunique and i.indpred is null), '[]') as uniques,
      coalesce((select json_agg(json_build_object('name', c.conname, 'cols', coalesce(${COLUMN_NAMES("c.conrelid", "c.conkey")}, '[]'),
          'def', pg_get_constraintdef(c.oid))) from pg_constraint c where c.conrelid = o.oid and c.contype = 'c'), '[]') as checks,
      coalesce((select json_agg(json_build_object('name', c.conname, 'cols', ${COLUMN_NAMES("c.conrelid", "c.conkey")},
          'to', (select ${SHOWN("f.relname")} from pg_class f join pg_namespace n on n.oid = f.relnamespace where f.oid = c.confrelid),
          'toCols', ${COLUMN_NAMES("c.confrelid", "c.confkey")}, 'deferrable', c.condeferrable) order by c.conname)
        from pg_constraint c where c.conrelid = o.oid and c.contype = 'f' and c.conparentid = 0), '[]') as links,
      coalesce((select json_agg(json_build_object('name', p.polname, 'cmd', p.polcmd, 'permissive', p.polpermissive,
          'roles', (select json_agg(case r when 0 then 'public' else pg_get_userbyid(r) end) from unnest(p.polroles) r),
          'using', pg_get_expr(p.polqual, p.polrelid), 'check', pg_get_expr(p.polwithcheck, p.polrelid)) order by p.polname)
        from pg_policy p where p.polrelid = o.oid), '[]') as policies,
      coalesce((select json_agg(distinct ${SHOWN("b.relname")}) from pg_rewrite w join pg_depend d on d.classid = 'pg_rewrite'::regclass and d.objid = w.oid
        join pg_class b on b.oid = d.refobjid and b.oid <> o.oid join pg_namespace n on n.oid = b.relnamespace where w.ev_class = o.oid), '[]') as reads
    from pg_class o join pg_namespace n on n.oid = o.relnamespace
    where o.relkind in ('r', 'p', 'v', 'm') and not o.relispartition and ${MINE} and (n.nspname <> 'auth' or o.relname = 'users')
    order by n.nspname <> 'public', o.relname`);
  const functions = await pg.json<Func>(`
    select ${SHOWN("o.proname")} as name, ${QUOTED("o.proname")} as sql,
      ${QUOTED("o.proname")} || '(' || oidvectortypes(o.proargtypes) || ')' as signature,
      coalesce((select json_agg(json_build_object('name', coalesce(o.proargnames[k.pos], ''), 'type', format_type(k.type, null)) order by k.pos)
        from unnest(o.proargtypes::oid[]) with ordinality k(type, pos) where k.pos <= o.pronargs - o.pronargdefaults), '[]') as args,
      o.provolatile = 'v' as volatile, o.prosecdef as definer, coalesce(pg_get_function_sqlbody(o.oid), o.prosrc) as body
    from pg_proc o join pg_namespace n on n.oid = o.pronamespace
    where o.prokind = 'f' and n.nspname <> 'auth' and o.prorettype not in ('trigger'::regtype, 'event_trigger'::regtype) and ${MINE}
    order by 1`);
  const byName = new Map(tables.map((table) => [table.name, table]));
  for (const table of tables) addLinksByName(table, byName);
  return { tables: byName, functions };
}

export const singular = (name: string): string =>
  name.replace(/^.*\./, "").replace(/ies$/i, "y").replace(/(ss|sh|ch|x)es$/i, "$1").replace(/([^s])s$/i, "$1");

/** Generated schemas often leave foreign keys out. "shop_id" with the type of shops.id is read as one. */
function addLinksByName(table: Table, tables: Map<string, Table>): void {
  if (table.kind !== "table" || table.name === "auth.users") return;
  for (const column of table.columns) {
    if (table.links.some((link) => link.cols.includes(column.name))) continue;
    const stem = column.name.match(/^(.+?)_?id$/i)?.[1]?.toLowerCase();
    if (!stem) continue;
    const isUser = /^(auth_?)?user$|^owner$/.test(stem);
    const target = [...tables.values()].find((other) =>
      other !== table && other.kind === "table" && other.key.length === 1 &&
      (singular(other.name).toLowerCase() === (isUser ? "user" : stem)) &&
      other.columns.find((c) => c.name === other.key[0])?.type === column.type);
    if (target) table.links.push({ name: null, cols: [column.name], to: target.name, toCols: target.key, deferrable: false });
  }
}

export interface Model extends Catalog {
  owner: Table;
  users: Table;
  membership: Table | null;
  label: string;
  /** For each table, the links that lead from a row to the customer who owns it. Null: no path. */
  paths: Map<string, Link[] | null>;
}

/** Shortest way from a table to the target over foreign keys. */
function pathTo(from: Table, target: Table, tables: Map<string, Table>): Link[] | null {
  const queue: { table: Table; path: Link[] }[] = [{ table: from, path: [] }];
  const seen = new Set([from.name]);
  for (const { table, path } of queue) {
    if (table === target) return path;
    const required = (link: Link): number => link.cols.every((col) => table.columns.find((c) => c.name === col)?.notNull) ? 0 : 1;
    for (const link of [...table.links].sort((a, b) => required(a) - required(b))) {
      const next = tables.get(link.to);
      if (next && !seen.has(next.name)) { seen.add(next.name); queue.push({ table: next, path: [...path, link] }); }
    }
  }
  return null;
}

function membershipOf(owner: Table, users: Table, tables: Table[]): Table | null {
  const found = tables.filter((table) => {
    const toOwner = table.links.find((link) => link.to === owner.name);
    if (!toOwner) return false;
    if (table === users) return true;
    const toUser = table.links.find((link) => link.to === users.name);
    if (!toUser || toUser === toOwner) return false;
    const both = [...toOwner.cols, ...toUser.cols];
    return /member|staff|team_?user|employee|profile/i.test(table.name) ||
      [table.key, ...table.uniques.map((u) => u.cols)].some((cols) => cols.length > 0 && cols.every((col) => both.includes(col)));
  });
  return found.sort((a, b) => Number(/member|staff|profile/i.test(b.name)) - Number(/member|staff|profile/i.test(a.name)))[0] ?? null;
}

export function chooseOwner(catalog: Catalog, wanted?: string): { model: Model; choice: OwnerChoice } | null {
  const tables = [...catalog.tables.values()].filter((table) => table.kind === "table");
  const mine = tables.filter((table) => table.name !== "auth.users");
  const auth = catalog.tables.get("auth.users")!;
  const usesAuth = mine.some((table) => table.links.some((link) => link.to === "auth.users"));
  const users = usesAuth ? auth : mine.find((table) => /^(app_?)?(users?|accounts?)$/i.test(table.name) && table.key.length === 1) ?? auth;

  const ranked = tables.filter((table) => table.key.length === 1).map((table) => {
    const reached = mine.filter((other) => other !== table && pathTo(other, table, catalog.tables)).length;
    const membership = table === users ? null : membershipOf(table, users, tables);
    // Users often sit above the customer table (someone created it), so a membership table weighs more.
    const score = reached + (membership ? mine.length / 2 : table === users ? 0 : -mine.length);
    const signIn = membership ? `${membership.name} links it to sign-ins` : table === users ? "it is the sign-in itself" : "nothing links it to sign-ins";
    const others = mine.filter((other) => other !== table).length;
    return { table, membership, reached, score, reason: `${reached} of ${others} other tables lead to it, and ${signIn}` };
  }).filter((entry) => entry.reached > 0 || entry.table.name === wanted).sort((a, b) => b.score - a.score);

  const best = ranked.find((entry) => entry.table.name === wanted) ?? ranked[0];
  if (!best) return null;
  const word = singular(best.table.name).replaceAll("_", " ");
  const label = word.charAt(0).toUpperCase() + word.slice(1);
  return {
    model: {
      ...catalog, owner: best.table, users, membership: best.membership, label,
      paths: new Map(mine.map((table) => [table.name, pathTo(table, best.table, catalog.tables)])),
    },
    choice: {
      table: best.table.name, label, reason: best.reason, users: users.name, membership: best.membership?.name ?? null,
      candidates: ranked.slice(0, 8).map(({ table, reason }) => ({ table: table.name, reason })),
    },
  };
}

const RESERVED = new Set(("all and any array as asc both case check column constraint create default desc distinct do else end except false for foreign from " +
  "grant group having in into leading limit not null offset on only or order primary references select some table then to true union unique user using when where window with").split(" "));
export const quote = (name: string): string =>
  /^[a-z_][a-z0-9_]*$/.test(name) && !RESERVED.has(name) ? name : `"${name.replaceAll('"', '""')}"`;

/** SQL that gives the owner's id for a row of the table that is in scope as `scope`. */
export function ownerOf(model: Model, table: Table, scope = table.sql): string | null {
  const path = model.paths.get(table.name) ?? (table === model.owner ? [] : null);
  if (!path) return null;
  const last = path.at(-1);
  const column = quote(last ? last.cols[last.toCols.indexOf(model.owner.key[0]!)] ?? last.cols[0]! : table.key[0]!);
  if (path.length <= 1) return `${scope}.${column}`;
  const alias = (depth: number): string => (depth < 0 ? scope : `t${depth + 1}`);
  const steps = path.slice(0, -1).map((link, i) => ({
    from: `${model.tables.get(link.to)!.sql} ${alias(i)}`,
    on: link.cols.map((col, n) => `${alias(i)}.${quote(link.toCols[n]!)} = ${alias(i - 1)}.${quote(col)}`).join(" and "),
  }));
  const joins = steps.slice(1).map((step) => ` join ${step.from} on ${step.on}`).join("");
  return `(select ${alias(steps.length - 1)}.${column} from ${steps[0]!.from}${joins} where ${steps[0]!.on})`;
}
