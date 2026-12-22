import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { Pool, PoolClient, types } from "pg";

types.setTypeParser(20, Number);

export const pool = new Pool({ connectionString: process.env.DATABASE_URL, max: 10 });

export async function tx<T>(work: (c: PoolClient) => Promise<T>): Promise<T> {
  const c = await pool.connect();
  try {
    await c.query("BEGIN");
    const out = await work(c);
    await c.query("COMMIT");
    return out;
  } catch (e) {
    await c.query("ROLLBACK");
    throw e;
  } finally {
    c.release();
  }
}

export async function migrate(dir = join(process.cwd(), "migrations")): Promise<void> {
  await tx(async (c) => {
    await c.query("SELECT pg_advisory_xact_lock(1)");
    await c.query("CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY)");
    for (const name of readdirSync(dir).filter((f) => f.endsWith(".sql")).sort()) {
      const done = await c.query("SELECT 1 FROM schema_migrations WHERE name = $1", [name]);
      if (done.rowCount) continue;
      await c.query(readFileSync(join(dir, name), "utf8"));
      await c.query("INSERT INTO schema_migrations VALUES ($1)", [name]);
    }
  });
}
