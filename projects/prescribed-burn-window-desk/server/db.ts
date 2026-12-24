import { DatabaseSync } from "node:sqlite";
import sql from "mssql";

export type Row = Record<string, unknown>;
export type Params = Record<string, string | number>;

// One SQL text with @named parameters runs on both engines; only the schema differs.
export interface Db {
  engine: "Microsoft SQL Server" | "SQLite";
  query<T = Row>(text: string, params?: Params): Promise<T[]>;
  run(text: string, params?: Params): Promise<number>;
  close(): Promise<void>;
}

const SQLITE_SCHEMA = `
CREATE TABLE IF NOT EXISTS requests (
  id TEXT PRIMARY KEY, visitor TEXT NOT NULL, unit_id TEXT NOT NULL, burn_date TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('pending','approved','returned')),
  weather TEXT NOT NULL, note TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS requests_open ON requests (visitor, unit_id, burn_date) WHERE status IN ('pending','approved');
CREATE TABLE IF NOT EXISTS audit (
  id TEXT PRIMARY KEY, visitor TEXT NOT NULL, unit_id TEXT NOT NULL, actor TEXT NOT NULL,
  action TEXT NOT NULL, detail TEXT NOT NULL, logged_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS audit_visitor ON audit (visitor, logged_at);
`;

export const SQLSERVER_SCHEMA = `
IF OBJECT_ID('dbo.requests') IS NULL CREATE TABLE dbo.requests (
  id NVARCHAR(36) NOT NULL PRIMARY KEY, visitor NVARCHAR(64) NOT NULL, unit_id NVARCHAR(16) NOT NULL, burn_date NVARCHAR(10) NOT NULL,
  status NVARCHAR(16) NOT NULL CHECK (status IN ('pending','approved','returned')),
  weather NVARCHAR(400) NOT NULL, note NVARCHAR(500) NOT NULL, created_at NVARCHAR(30) NOT NULL);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'requests_open')
  CREATE UNIQUE INDEX requests_open ON dbo.requests (visitor, unit_id, burn_date) WHERE status IN ('pending','approved');
IF OBJECT_ID('dbo.audit') IS NULL CREATE TABLE dbo.audit (
  id NVARCHAR(36) NOT NULL PRIMARY KEY, visitor NVARCHAR(64) NOT NULL, unit_id NVARCHAR(16) NOT NULL, actor NVARCHAR(40) NOT NULL,
  action NVARCHAR(40) NOT NULL, detail NVARCHAR(700) NOT NULL, logged_at NVARCHAR(30) NOT NULL);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'audit_visitor')
  CREATE INDEX audit_visitor ON dbo.audit (visitor, logged_at);
`;

function sqlite(path: string): Db {
  const db = new DatabaseSync(path);
  db.exec(SQLITE_SCHEMA);
  return {
    engine: "SQLite",
    query: async <T>(text: string, params: Params = {}) => db.prepare(text).all(params) as T[],
    run: async (text, params = {}) => Number(db.prepare(text).run(params).changes),
    close: async () => db.close(),
  };
}

async function sqlServer(url: string): Promise<Db> {
  const pool = await new sql.ConnectionPool(url).connect();
  await pool.request().batch(SQLSERVER_SCHEMA);
  const request = (params: Params) => {
    const r = pool.request();
    for (const [k, v] of Object.entries(params)) r.input(k, v);
    return r;
  };
  return {
    engine: "Microsoft SQL Server",
    query: async <T>(text: string, params: Params = {}) => (await request(params).query(text)).recordset as T[],
    run: async (text, params = {}) => (await request(params).query(text)).rowsAffected[0] ?? 0,
    close: async () => pool.close(),
  };
}

export async function openDb(env: NodeJS.ProcessEnv = process.env): Promise<Db> {
  return env.SQLSERVER_URL ? sqlServer(env.SQLSERVER_URL) : sqlite(env.SQLITE_PATH ?? ":memory:");
}
