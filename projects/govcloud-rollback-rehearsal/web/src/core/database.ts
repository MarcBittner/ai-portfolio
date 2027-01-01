import type { PGlite } from "@electric-sql/pglite";
import { parseMigrations, splitSql, type MigrationFile, type Statement } from "./sql.ts";
import { InputError, type DbRun, type Lost, type Query, type QueryResult } from "./types.ts";

type Row = Record<string, any>;
export type Sql = Pick<PGlite, "exec" | "query">;

export const errorText = (e: unknown): string => {
  const x = e as { message?: string; code?: string };
  return x?.code ? `${x.message} (${x.code})` : String(x?.message ?? e);
};

/** Runs fn inside a savepoint. Returns the error, and undoes the work when it failed or keep is false. */
export async function attempt(pg: Sql, keep: boolean, fn: () => Promise<unknown>): Promise<string | null> {
  await pg.exec("SAVEPOINT try");
  let error: string | null = null;
  try {
    await fn();
  } catch (e) {
    error = errorText(e);
  }
  if (error !== null || !keep) await pg.exec("ROLLBACK TO SAVEPOINT try");
  await pg.exec("RELEASE SAVEPOINT try");
  return error;
}

/** Everything in fn happens in one transaction that is undone, so the same engine serves the next rehearsal. */
export async function scratch<T>(pg: Sql, fn: () => Promise<T>): Promise<T> {
  await pg.exec("ROLLBACK; BEGIN; SET LOCAL search_path TO public");
  try {
    return await fn();
  } finally {
    await pg.exec("ROLLBACK");
  }
}

// Ownership, grants and search_path in a dump name roles and schemas that the scratch database does not have.
const SKIP_IN_DUMP = /^(SET\s|RESET\s|GRANT\s|REVOKE\s|COMMENT\s|ALTER\s[\s\S]*\sOWNER\s+TO\s|SELECT\s+pg_catalog\.set_config|CREATE\s+SCHEMA\s+public\b)/i;

export async function loadSchema(pg: Sql, text: string): Promise<void> {
  const statements = splitSql(text).filter((s) => !SKIP_IN_DUMP.test(s.sql));
  if (!statements.length) throw new InputError("schema", "No tables here. Paste the output of `pg_dump --schema-only` and a few made-up rows.");
  for (const s of statements) {
    if (/^(begin|commit|rollback|start|end|abort)\b/i.test(s.sql)) continue;
    if (/^copy\b/i.test(s.sql)) throw new InputError("schema", "COPY data cannot be read. Use `pg_dump --inserts` for the rows.", s.line);
    const error = await attempt(pg, true, () => pg.exec(s.sql));
    if (error) throw new InputError("schema", `PostgreSQL refuses this statement: ${error}`, s.line);
  }
}

// An index can only be built CONCURRENTLY outside a transaction. The resulting tables are the same.
const runnable = (sql: string) => sql.replace(/^(create\s+(?:unique\s+)?index|drop\s+index)\s+concurrently\b/i, "$1");

export const runStatement = (pg: Sql, s: Pick<Statement, "sql">) => pg.exec(runnable(s.sql));

export async function runFiles(pg: Sql, files: MigrationFile[]): Promise<DbRun["migrationError"]> {
  for (const f of files) {
    let line = f.statements[0].line;
    const error = await attempt(pg, true, async () => {
      for (const s of f.statements) {
        line = s.line;
        await runStatement(pg, s);
      }
    });
    if (error) return { file: f.name, line, error };
  }
  return null;
}

const SAMPLE_VALUES: [RegExp, string][] = [
  [/\[\]$/, "'{}'"],
  [/^(smallint|integer|bigint|numeric|real|double precision|oid)/, "1"],
  [/^(text|character|"char"|name|unknown)/, "'sample'"],
  [/^boolean/, "true"],
  [/^uuid/, "'00000000-0000-4000-8000-000000000001'"],
  [/^(timestamp|date)/, "now()"],
  [/^time/, "'12:00'"],
  [/^interval/, "'1 day'"],
  [/^jsonb?/, "'{}'"],
  [/^(inet|cidr)/, "'192.0.2.1'"],
];

/** Sends one statement. $1, $2 ... get a sample value of the type PostgreSQL derives for them. */
export async function send(pg: Sql, sql: string): Promise<void> {
  if (!/\$\d/.test(sql)) {
    await pg.exec(sql);
    return;
  }
  await pg.exec("DEALLOCATE ALL");
  await pg.exec(`PREPARE rehearsed AS ${sql}`);
  const { rows } = await pg.query<Row>(
    "SELECT format_type(t, NULL) AS type FROM pg_prepared_statements, unnest(parameter_types) WITH ORDINALITY AS u(t, n) WHERE name = 'rehearsed' ORDER BY n",
  );
  const values = rows.map(({ type }) => {
    const value = SAMPLE_VALUES.find(([rx]) => rx.test(type))?.[1] ?? "NULL";
    return `CAST(${value} AS ${type === "unknown" ? "text" : type})`;
  });
  await pg.exec(values.length ? `EXECUTE rehearsed(${values.join(", ")})` : "EXECUTE rehearsed");
}

export async function tryAll(pg: Sql, queries: Query[]): Promise<(string | null)[]> {
  const out: (string | null)[] = [];
  for (const q of queries) out.push(await attempt(pg, false, () => send(pg, q.sql)));
  return out;
}

const USER_SCHEMAS = "n.nspname NOT IN ('pg_catalog', 'information_schema') AND n.nspname NOT LIKE 'pg\\_%'";
const NOT_EXTENSION = (catalog: string, alias: string) =>
  `NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = '${catalog}'::regclass AND d.objid = ${alias}.oid AND d.deptype = 'e')`;

export interface Column {
  table: string;
  oid: number;
  att: number;
  name: string;
  type: string;
  notnull: boolean;
  dflt: string | null;
  /** rows that hold a value */
  filled: number;
}

export interface Shape {
  tables: { oid: number; name: string; file: number; rows: number }[];
  columns: Column[];
  constraints: { table: string; name: string; def: string }[];
  indexes: { table: string; name: string; def: string }[];
  /** views, triggers, functions and enums, as text */
  others: string[];
}

export async function shape(pg: Sql): Promise<Shape> {
  const all = async (sql: string) => (await pg.query<Row>(sql)).rows;
  const tables = (await all(`SELECT c.oid::int AS oid, c.oid::regclass::text AS name, c.relfilenode::int AS file
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE c.relkind IN ('r', 'p') AND ${USER_SCHEMAS} AND ${NOT_EXTENSION("pg_class", "c")} ORDER BY 2`)) as Shape["tables"];
  const columns = (await all(`SELECT c.oid::regclass::text AS "table", c.oid::int AS oid, a.attnum::int AS att, a.attname::text AS name,
      format_type(a.atttypid, a.atttypmod) AS type, a.attnotnull AS "notnull",
      coalesce(pg_get_expr(d.adbin, d.adrelid), CASE WHEN a.attidentity <> '' THEN 'identity ' || a.attidentity::text END) AS dflt, 0 AS filled
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace JOIN pg_attribute a ON a.attrelid = c.oid
    LEFT JOIN pg_attrdef d ON d.adrelid = c.oid AND d.adnum = a.attnum
    WHERE c.relkind IN ('r', 'p') AND a.attnum > 0 AND NOT a.attisdropped AND ${USER_SCHEMAS}
      AND ${NOT_EXTENSION("pg_class", "c")} ORDER BY 1, 3`)) as Column[];
  for (const t of tables) {
    const mine = columns.filter((c) => c.oid === t.oid);
    const counts = mine.map((c, i) => `count(${quote(c.name)})::int AS c${i}`);
    const [row] = await all(`SELECT ${["count(*)::int AS n", ...counts].join(", ")} FROM ${t.name}`);
    t.rows = row.n;
    mine.forEach((c, i) => (c.filled = row[`c${i}`]));
  }
  const constraints = (await all(`SELECT k.conrelid::regclass::text AS "table", k.conname::text AS name, pg_get_constraintdef(k.oid) AS def
    FROM pg_constraint k JOIN pg_namespace n ON n.oid = k.connamespace
    WHERE k.conrelid <> 0 AND k.contype IN ('c', 'f', 'p', 'u', 'x') AND ${USER_SCHEMAS} ORDER BY 1, 2`)) as Shape["constraints"];
  const indexes = (await all(`SELECT i.indrelid::regclass::text AS "table", i.indexrelid::regclass::text AS name, pg_get_indexdef(i.indexrelid) AS def
    FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE ${USER_SCHEMAS} ORDER BY 1, 2`)) as Shape["indexes"];
  const others = (await all(`SELECT 'view ' || c.oid::regclass || ' ' || pg_get_viewdef(c.oid) AS x FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
      WHERE c.relkind IN ('v', 'm') AND ${USER_SCHEMAS} AND ${NOT_EXTENSION("pg_class", "c")}
    UNION ALL SELECT pg_get_triggerdef(t.oid) FROM pg_trigger t WHERE NOT t.tgisinternal
    UNION ALL SELECT p.oid::regprocedure || ' ' || p.prosrc FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
      WHERE ${USER_SCHEMAS} AND ${NOT_EXTENSION("pg_proc", "p")}
    UNION ALL SELECT 'enum ' || e.enumtypid::regtype || ' ' || string_agg(e.enumlabel, ',' ORDER BY e.enumsortorder) FROM pg_enum e GROUP BY e.enumtypid
    ORDER BY 1`)).map((r) => r.x as string);
  return { tables, columns, constraints, indexes, others };
}

export const quote = (name: string) => (/^[a-z_][a-z0-9_]*$/.test(name) ? name : `"${name.replaceAll('"', '""')}"`);

/** Columns and tables with values that the newer shape no longer has. A renamed column keeps its number, so it is not lost. */
export function lostData(before: Shape, after: Shape): Lost[] {
  const out: Lost[] = [];
  for (const t of before.tables) if (t.rows && !after.tables.some((x) => x.oid === t.oid)) out.push({ what: `table ${t.name}`, rows: t.rows });
  for (const c of before.columns) {
    const tableStays = after.tables.some((t) => t.oid === c.oid);
    if (c.filled && tableStays && !after.columns.some((x) => x.oid === c.oid && x.att === c.att)) out.push({ what: `${c.table}.${c.name}`, rows: c.filled });
  }
  return out;
}

export async function runDatabase(pg: Sql, schema: string, migrations: string, running: Query[], candidate: Query[]): Promise<DbRun> {
  const files = parseMigrations(migrations);
  return scratch(pg, async () => {
    await loadSchema(pg, schema);
    const version = (await pg.query<Row>("SELECT current_setting('server_version') AS v")).rows[0].v;
    const before = await shape(pg);
    const [run0, cand0] = [await tryAll(pg, running), await tryAll(pg, candidate)];
    const migrationError = await runFiles(pg, files);
    const after = await shape(pg);
    const [run1, cand1] = [await tryAll(pg, running), await tryAll(pg, candidate)];
    const join = (qs: Query[], a: (string | null)[], b: (string | null)[]): QueryResult[] =>
      qs.map((query, i) => ({ query, before: a[i], after: b[i] }));
    return {
      engine: `PostgreSQL ${version.split(" ")[0]}`,
      running: join(running, run0, run1),
      candidate: join(candidate, cand0, cand1),
      lost: lostData(before, after),
      rewritten: before.tables.filter((t) => t.rows && after.tables.some((x) => x.oid === t.oid && x.file !== t.file)).map((t) => t.name),
      migrationError,
      statements: files.reduce((n, f) => n + f.statements.length, 0),
    };
  });
}
