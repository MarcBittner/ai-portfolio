import { readFile, readdir } from "node:fs/promises";
import path from "node:path";
import { Pool, type PoolClient } from "pg";

const holder = globalThis as unknown as { pool?: Pool; ready?: Promise<void> };

function pool() {
  holder.pool ??= new Pool({ connectionString: process.env.DATABASE_URL, max: 6 });
  return holder.pool;
}

async function load(force: boolean) {
  const client = await pool().connect();
  try {
    await client.query("begin");
    await client.query("select pg_advisory_xact_lock(727)");
    const found = await client.query("select to_regclass('app.brands') as t");
    if (force || !found.rows[0].t) {
      await client.query("drop schema if exists app cascade");
      const root = path.join(process.cwd(), "supabase");
      for (const file of (await readdir(path.join(root, "migrations"))).sort()) {
        await client.query(await readFile(path.join(root, "migrations", file), "utf8"));
      }
      await client.query(await readFile(path.join(root, "seed.sql"), "utf8"));
    }
    await client.query("commit");
  } catch (error) {
    await client.query("rollback");
    throw error;
  } finally {
    client.release();
  }
}

export function ready() {
  holder.ready ??= load(false).catch((error) => {
    holder.ready = undefined;
    throw error;
  });
  return holder.ready;
}

export async function reset() {
  await load(true);
}

export async function end() {
  await holder.pool?.end();
  holder.pool = undefined;
  holder.ready = undefined;
}

/** Runs as the signed-in user: the app_user role plus the JWT claim the policies read, both scoped to the transaction. */
export async function asUser<T>(userId: string | null, work: (db: PoolClient) => Promise<T>): Promise<T> {
  await ready();
  const client = await pool().connect();
  try {
    await client.query("begin");
    await client.query("set local role app_user");
    await client.query("select set_config('request.jwt.claims', $1, true)", [JSON.stringify({ sub: userId ?? "" })]);
    const result = await work(client);
    await client.query("commit");
    return result;
  } catch (error) {
    await client.query("rollback");
    throw error;
  } finally {
    client.release();
  }
}

/** Owner connection, bypasses policies. Only for the seat list and the product team's funnel. */
export async function asOperator<T extends Record<string, unknown>>(sql: string, values: unknown[] = []): Promise<T[]> {
  await ready();
  return (await pool().query(sql, values)).rows as T[];
}
