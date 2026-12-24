import type { Failure, Files, Options, Row, Step } from "./types.ts";

export interface Statement { key: string; file: string; line: number; sql: string }

interface Reply { rows: Record<string, unknown>[]; affectedRows?: number; command?: string }
export interface Db {
  query(sql: string, params?: unknown[], options?: { parsers?: Record<number, (value: string) => unknown> }): Promise<unknown>;
  exec(sql: string): Promise<unknown>;
  describeQuery(sql: string): Promise<{ queryParams: { dataTypeID: number }[] }>;
}

export interface PgError extends Error { code?: string; severity?: string; constraint?: string; table?: string; detail?: string }

/** Postgres itself is gone. Nothing it answers afterwards can be trusted. */
export class EngineDied extends Error {}

const asText = new Proxy({}, { get: () => (value: string) => value }) as Record<number, (value: string) => unknown>;

/** One place through which all SQL goes, so that a hang or a crash can be blamed on a statement. */
export class Pg {
  current: Step = { key: "", sql: "" };
  private readonly db: Db;
  private readonly onStep: (step: Step) => void;

  constructor(db: Db, onStep: (step: Step) => void = () => {}) {
    this.db = db;
    this.onStep = onStep;
  }

  at(key: string, place?: { file: string; line: number }): void {
    this.current = { key, sql: "", ...(place && { file: place.file, line: place.line }) };
  }

  private async guard<T>(sql: string, run: () => Promise<T>): Promise<T> {
    this.current = { ...this.current, sql };
    this.onStep(this.current);
    try {
      return await run();
    } catch (error) {
      const { code, severity, message } = error as PgError;
      if (!code || severity === "PANIC" || severity === "FATAL") throw new EngineDied(`Postgres stopped working: ${message}`);
      throw error;
    }
  }

  /** Every value comes back as Postgres wrote it, so that rows compare as plain text. */
  async rows(sql: string): Promise<Row[]> {
    return (await this.run(sql, asText)).rows as Row[];
  }

  async json<T>(sql: string): Promise<T[]> {
    return (await this.run(sql)).rows as T[];
  }

  private run(sql: string, parsers?: Record<number, (value: string) => unknown>): Promise<Reply> {
    return this.guard(sql, async () => {
      const reply = (await this.db.query(sql, [], parsers && { parsers })) as Reply;
      // After a stack overflow this build answers every statement with an empty result and no command
      // tag. Read as "no rows", that would turn a crash into "kept apart".
      if (!reply.command) throw new EngineDied("Postgres stopped working on this statement.");
      return reply;
    });
  }

  async paramTypes(sql: string): Promise<number[]> {
    return this.guard(sql, async () => (await this.db.describeQuery(sql)).queryParams.map((p) => p.dataTypeID));
  }

  /** Runs in a transaction that is always rolled back. */
  async discard<T>(body: () => Promise<T>): Promise<T> {
    await this.rows("begin");
    try {
      return await body();
    } finally {
      await this.rows("rollback");
    }
  }

  async savepoint<T>(body: () => Promise<T>): Promise<T> {
    await this.rows("savepoint attempt");
    try {
      const value = await body();
      await this.rows("release savepoint attempt");
      return value;
    } catch (error) {
      if (!(error instanceof EngineDied)) await this.rows("rollback to savepoint attempt");
      throw error;
    }
  }
}

const IGNORED = /(^|\/)(node_modules|\.git|\.next|dist|build|out|coverage|\.turbo|\.vercel)\//;
const WANTED = /\.(tsx?|jsx?|mjs|cjs|sql|css|html)$|(^|\/)(package|tsconfig|components)\.json$/;
export const isRelevant = (path: string): boolean => WANTED.test(path) && !IGNORED.test(`/${path}`);

/** Drops the folder that a zip or a folder picker puts around everything. */
export function stripRoot(files: Files): Files {
  const names = Object.keys(files);
  const root = names[0]?.match(/^[^/]+\//)?.[0];
  if (!root || files["package.json"] || !names.every((name) => name.startsWith(root))) return files;
  if (/^(supabase|drizzle|prisma|migrations|app|src)\/$/.test(root)) return files;
  return stripRoot(Object.fromEntries(names.map((name) => [name.slice(root.length), files[name]!])));
}

const SOURCES = [
  /(^|\/)supabase\/migrations\/[^/]+\.sql$/,
  /(^|\/)drizzle\/([^/]+\/)?[^/]+\.sql$/,
  /(^|\/)prisma\/migrations\/[^/]+\/migration\.sql$/,
  /(^|\/)migrations\/[^/]+\.sql$/,
  /(^|\/)(schema|structure)\.sql$/,
  /\.sql$/,
];

export function findMigrations(files: Files): string[] {
  for (const source of SOURCES) {
    const found = Object.keys(files).filter((name) => source.test(name)).sort();
    if (found.length) return found;
  }
  return [];
}

const TOKEN = new RegExp(
  [
    /(--[^\n]*|\/\*[\s\S]*?\*\/|^\\[^\n]*|^copy\s[^;]*\sfrom\s+stdin[^;]*;[\s\S]*?^\\\.)/, // comments, psql commands, COPY data
    /\be'(?:\\[\s\S]|''|[^'\\])*'/, /'(?:''|[^'])*'/, /"(?:""|[^"])*"/, { source: String.raw`(\$\w*\$)[\s\S]*?\2` },
    /\bbegin\s+atomic\b[\s\S]*?\bend\b/, /(;)/,
  ].map((part) => part.source).join("|"),
  "gim",
);

export function splitSql(file: string, text: string): Statement[] {
  const statements: Statement[] = [];
  let start = 0;
  const push = (end: number): void => {
    const sql = text.slice(start, end).trim();
    if (sql) {
      const line = text.slice(0, start + text.slice(start).search(/\S/)).split("\n").length;
      statements.push({ key: `${file}:${line}`, file, line, sql });
    }
  };
  for (const match of text.matchAll(TOKEN)) {
    const end = match.index + match[0].length;
    if (match[1] && !text.slice(start, match.index).trim()) start = end;
    if (match[3]) { push(match.index); start = end; }
  }
  push(text.length);
  return statements;
}

const NAME = String.raw`((?:"[^"]+"|\w+)(?:\.(?:"[^"]+"|\w+))?)`;
const AFFECTS = [
  String.raw`^create\s+(?:or\s+replace\s+)?(?:unlogged\s+|recursive\s+|materialized\s+)*(?:table|view|function)\s+(?:if\s+not\s+exists\s+)?${NAME}`,
  String.raw`^alter\s+(?:table|view)\s+(?:if\s+exists\s+)?(?:only\s+)?${NAME}`,
  String.raw`^(?:create|alter|drop)\s+(?:or\s+replace\s+)?(?:constraint\s+)?(?:policy|trigger)\s[\s\S]*?\son\s+${NAME}`,
  String.raw`^(?:grant|revoke)\s[\s\S]*?\son\s+(?:table\s+)?${NAME}`,
].map((source) => new RegExp(source, "i"));

/** The object whose results cannot be trusted when this statement did not run. */
export function affects(sql: string): string | null {
  for (const pattern of AFFECTS) {
    const name = sql.match(pattern)?.[1];
    if (name) return name.replaceAll('"', "").replace(/^public\./, "");
  }
  return null;
}

/**
 * What hosted Postgres products put around the app's own schema. Until 2026 every new table in "public" was
 * granted to both browser roles; since then a project has to grant it itself. The wider grants are used here,
 * because tables made before keep them: https://supabase.com/changelog/45329
 */
export const PLATFORM = `
create role anon nologin;
create role authenticated nologin;
create role service_role nologin bypassrls;
create schema auth;
create schema extensions;
create table auth.users (
  id uuid primary key default gen_random_uuid(), email text, phone text,
  raw_user_meta_data jsonb default '{}', raw_app_meta_data jsonb default '{}', created_at timestamptz default now()
);
create function auth.jwt() returns jsonb language sql stable
  as $$ select coalesce(nullif(current_setting('request.jwt.claims', true), ''), '{}')::jsonb $$;
create function auth.uid() returns uuid language sql stable as $$ select nullif(auth.jwt() ->> 'sub', '')::uuid $$;
create function auth.role() returns text language sql stable as $$ select auth.jwt() ->> 'role' $$;
grant usage on schema public, auth, extensions to anon, authenticated, service_role;
alter default privileges in schema public grant all on tables to anon, authenticated, service_role;
alter default privileges in schema public grant all on sequences to anon, authenticated, service_role;
alter default privileges in schema public grant all on functions to anon, authenticated, service_role;
`;

// A low stack limit makes endless recursion an ordinary error. At the default, it kills this build of Postgres.
export const SESSION = "reset all; set search_path = public, extensions; set max_stack_depth = '100kB'";

const TRANSACTION = /^(begin|commit|end|rollback|start\s+transaction)(\s+(work|transaction))?$/i;

export async function load(pg: Pg, files: Files, options: Options): Promise<{ statements: Statement[]; failures: Failure[] }> {
  const run = async (sql: string): Promise<void> => {
    for (const part of splitSql("", sql)) await pg.rows(part.sql);
  };
  pg.at("platform");
  await run(PLATFORM);

  const sources = findMigrations(files).map((name) => [name, files[name]!] as const);
  if (options.fix.trim()) sources.push(["your fix", options.fix]);
  const statements: Statement[] = [];
  const failures: Failure[] = [];
  for (const [name, text] of sources) {
    await run(SESSION);
    for (const statement of splitSql(name, text)) {
      if (TRANSACTION.test(statement.sql)) continue;
      const fail = (message: string): void => {
        failures.push({ file: name, line: statement.line, sql: statement.sql, message, affects: affects(statement.sql) });
      };
      const skipped = options.skip[statement.key];
      if (skipped) { fail(skipped); continue; }
      pg.at(statement.key, statement);
      statements.push(statement);
      try {
        await runWithRoles(pg, statement.sql);
      } catch (error) {
        if (error instanceof EngineDied) throw error;
        fail((error as Error).message);
      }
    }
  }
  await run(SESSION);
  return { statements, failures };
}

/** Dumps name the roles of the server they came from. They are created on demand, as strong as an owner is there. */
async function runWithRoles(pg: Pg, sql: string): Promise<void> {
  for (let round = 0; ; round++) {
    try {
      await pg.rows(sql);
      return;
    } catch (error) {
      const role = (error as Error).message?.match(/^role "(.+)" does not exist$/)?.[1];
      if (!role || round > 5) throw error;
      await pg.rows(`create role "${role}" nologin superuser`);
    }
  }
}
