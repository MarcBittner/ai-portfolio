import { readFileSync } from "node:fs";
import { join } from "node:path";

export type Value = string | number | null;
export type Row = Record<string, Value>;

export interface Warehouse {
  kind: "duckdb" | "snowflake";
  query(sql: string, params?: Value[]): Promise<Row[]>;
  /** Returns the number of rows changed. */
  run(sql: string, params?: Value[]): Promise<number>;
}

export const sqlFile = (name: string) => readFileSync(join(process.cwd(), "sql", name), "utf8");

export const statements = (script: string) =>
  script
    .split("\n")
    .filter((line) => !line.trimStart().startsWith("--"))
    .join("\n")
    .split(";")
    .map((s) => s.trim())
    .filter(Boolean);

export const PING = "SELECT 1 AS ok";

export const log: { sql: string; rows: number; at: string }[] = [];

function record(sql: string, rows: number) {
  if (sql === PING) return;
  log.unshift({ sql: sql.trim(), rows, at: new Date().toISOString() });
  log.length = Math.min(log.length, 12);
}

export async function duckdbWarehouse(): Promise<Warehouse> {
  const { DuckDBInstance } = await import("@duckdb/node-api");
  const instance = await DuckDBInstance.create(":memory:", { memory_limit: "128MB", threads: "1" });
  const db = await instance.connect();
  for (const file of ["01_tables.sql", "02_views.sql", "03_seed.sql"]) {
    for (const s of statements(sqlFile(file))) await db.run(s);
  }
  // One connection, so statements take turns.
  let tail: Promise<unknown> = Promise.resolve();
  const next = <T>(work: () => Promise<T>) => {
    const result = tail.then(work);
    tail = result.catch(() => {});
    return result;
  };
  return {
    kind: "duckdb",
    query: (sql, params = []) =>
      next(async () => {
        const reader = await db.runAndReadAll(sql, params);
        const rows = reader.getRowObjectsJson().map(lowerKeys);
        record(sql, rows.length);
        return rows;
      }),
    run: (sql, params = []) =>
      next(async () => {
        const changed = (await db.run(sql, params)).rowsChanged;
        record(sql, changed);
        return changed;
      }),
  };
}

export function connectionOptions(env: Record<string, string | undefined>, readToken = () => readFileSync("/snowflake/session/token", "utf8")) {
  const need = (name: string) => {
    const value = env[name];
    if (!value) throw new Error(`${name} is not set`);
    return value;
  };
  // SPCS sets the host and account and mounts a short-lived OAuth token, so no password is stored.
  return {
    account: need("SNOWFLAKE_ACCOUNT"),
    host: need("SNOWFLAKE_HOST"),
    authenticator: "OAUTH",
    token: readToken(),
    warehouse: need("SNOWFLAKE_WAREHOUSE"),
    database: need("SNOWFLAKE_DATABASE"),
    schema: need("SNOWFLAKE_SCHEMA"),
  };
}

export async function snowflakeWarehouse(): Promise<Warehouse> {
  const snowflake = (await import("snowflake-sdk")).default;
  async function execute(sql: string, params: Value[]) {
    // A new connection each time picks up the rotated token.
    const connection = snowflake.createConnection(connectionOptions(process.env));
    await new Promise<void>((ok, fail) => connection.connect((err) => (err ? fail(err) : ok())));
    try {
      return await new Promise<{ rows: Row[]; changed: number }>((ok, fail) =>
        connection.execute({
          sqlText: sql.replace(/;\s*$/, ""),
          binds: params as never,
          complete: (err, statement, rows) =>
            err ? fail(err) : ok({ rows: (rows ?? []).map(lowerKeys), changed: statement.getNumUpdatedRows() ?? 0 }),
        }),
      );
    } finally {
      connection.destroy(() => {});
    }
  }
  return {
    kind: "snowflake",
    async query(sql, params = []) {
      const { rows } = await execute(sql, params);
      record(sql, rows.length);
      return rows;
    },
    async run(sql, params = []) {
      const { changed } = await execute(sql, params);
      record(sql, changed);
      return changed;
    },
  };
}

function lowerKeys(row: object): Row {
  return Object.fromEntries(Object.entries(row).map(([k, v]) => [k.toLowerCase(), v as Value]));
}

const store = globalThis as { warehouse?: Promise<Warehouse> };

export function warehouse(): Promise<Warehouse> {
  store.warehouse ??= process.env.WAREHOUSE === "snowflake" ? snowflakeWarehouse() : duckdbWarehouse();
  return store.warehouse;
}

export async function reset() {
  const db = await warehouse();
  for (const s of statements(sqlFile("03_seed.sql"))) await db.run(s);
}
