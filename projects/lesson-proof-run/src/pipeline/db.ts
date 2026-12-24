import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import pg from "pg";

export type Tx = pg.PoolClient;
export type Db = pg.Pool;

// count(*) and bigint ids fit in a double here
pg.types.setTypeParser(20, Number);

export const ROOT = process.env.APP_ROOT ?? process.cwd();

export function connect(url = process.env.DATABASE_URL, max = 8): Db {
  if (!url) throw new Error("DATABASE_URL is not set");
  const pool = new pg.Pool({ connectionString: url, max });
  pool.on("error", (e) => console.error("database connection lost:", e.message));
  return pool;
}

/** Runs a transaction. Two transactions that block each other are tried again. */
export async function tx<T>(db: Db, f: (t: Tx) => Promise<T>): Promise<T> {
  for (let tries = 0; ; tries++) {
    const t = await db.connect();
    try {
      await t.query("begin");
      const out = await f(t);
      await t.query("commit");
      return out;
    } catch (e) {
      await t.query("rollback").catch(() => {});
      const code = (e as { code?: string }).code;
      if ((code === "40P01" || code === "40001") && tries < 5) continue;
      throw e;
    } finally {
      t.release();
    }
  }
}

/** Applies the files of supabase/migrations in order, each once. */
export async function migrate(db: Db, root = ROOT) {
  await db.query("create schema if not exists supabase_migrations");
  await db.query("create table if not exists supabase_migrations.schema_migrations (version text primary key, name text)");
  const { rows } = await db.query("select to_regprocedure('auth.uid()') is not null as ok");
  if (!rows[0].ok) await db.query(readFileSync(join(root, "supabase/local/auth_shim.sql"), "utf8"));
  const dir = join(root, "supabase/migrations");
  for (const f of readdirSync(dir).filter((x) => x.endsWith(".sql")).sort()) {
    const [version, ...name] = f.replace(".sql", "").split("_");
    await tx(db, async (t) => {
      const done = await t.query("insert into supabase_migrations.schema_migrations values ($1, $2) on conflict do nothing", [version, name.join("_")]);
      if (done.rowCount) await t.query(readFileSync(join(dir, f), "utf8"));
    });
  }
}
