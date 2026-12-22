import { readdir, readFile } from "node:fs/promises";
import pg from "pg";

const DIR = new URL("../../migrations/", import.meta.url);

export async function migrate(pool: pg.Pool): Promise<string[]> {
  const c = await pool.connect();
  const applied: string[] = [];
  try {
    await c.query("CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY)");
    for (const name of (await readdir(DIR)).filter((f) => f.endsWith(".sql")).sort()) {
      await c.query("BEGIN");
      const fresh = await c.query("INSERT INTO schema_migrations VALUES ($1) ON CONFLICT DO NOTHING", [name]);
      if (fresh.rowCount) {
        await c.query(await readFile(new URL(name, DIR), "utf8"));
        applied.push(name);
      }
      await c.query("COMMIT");
    }
  } catch (e) {
    await c.query("ROLLBACK");
    throw e;
  } finally {
    c.release();
  }
  return applied;
}
