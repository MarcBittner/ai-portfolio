import { PGlite } from "@electric-sql/pglite";
import pg from "pg";

export type Row = Record<string, any>;
export type Sql = { query(text: string, params?: unknown[]): Promise<Row[]> };
export type Db = Sql & { tx<T>(fn: (q: Sql) => Promise<T>): Promise<T>; close(): Promise<void>; engine: string };

export const SCHEMA = [
  `CREATE TABLE IF NOT EXISTS verification (
     id serial PRIMARY KEY, scenario text NOT NULL, idem text NOT NULL UNIQUE, status text NOT NULL,
     attempts int NOT NULL DEFAULT 0, round int NOT NULL DEFAULT 1, run_after bigint NOT NULL DEFAULT 0,
     fault_injection boolean NOT NULL DEFAULT false, request270 text, response271 text,
     breakdown jsonb, problems jsonb NOT NULL DEFAULT '[]', restrictions jsonb NOT NULL DEFAULT '[]', updated_at timestamptz NOT NULL DEFAULT now())`,
  `CREATE TABLE IF NOT EXISTS event (id serial PRIMARY KEY, verification_id int NOT NULL REFERENCES verification(id) ON DELETE CASCADE,
     kind text NOT NULL, tool text, detail text NOT NULL, chosen_by text, at timestamptz NOT NULL DEFAULT now())`,
  `CREATE TABLE IF NOT EXISTS pms_benefits (pms_id text PRIMARY KEY, version int NOT NULL, breakdown jsonb NOT NULL, verification_id int NOT NULL, written_by text NOT NULL, note text)`,
];

export async function openDb(url = process.env.DATABASE_URL): Promise<Db> {
  let db: Db;
  if (url) {
    const pool = new pg.Pool({ connectionString: url, max: 5 });
    db = {
      engine: "PostgreSQL",
      query: async (t, p) => (await pool.query(t, p)).rows,
      tx: async (fn) => {
        const c = await pool.connect();
        try {
          await c.query("BEGIN");
          const out = await fn({ query: async (t, p) => (await c.query(t, p)).rows });
          await c.query("COMMIT");
          return out;
        } catch (e) {
          await c.query("ROLLBACK");
          throw e;
        } finally {
          c.release();
        }
      },
      close: () => pool.end(),
    };
  } else {
    const lite = new PGlite();
    db = {
      engine: "PostgreSQL (PGlite, in process)",
      query: async (t, p) => (await lite.query<Row>(t, p as any[])).rows,
      tx: (fn) => lite.transaction((tx) => fn({ query: async (t, p) => (await tx.query<Row>(t, p as any[])).rows })) as Promise<any>,
      close: () => lite.close(),
    };
  }
  for (const statement of SCHEMA) await db.query(statement);
  return db;
}

export const reset = (db: Db) => db.query("TRUNCATE verification, event, pms_benefits RESTART IDENTITY CASCADE");
