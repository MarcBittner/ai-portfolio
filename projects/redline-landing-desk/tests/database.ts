import { readFileSync } from "node:fs";
import { Client } from "pg";

/** A database of its own, so that running the tests can never touch the one DATABASE_URL names. */
export async function testDatabase(): Promise<void> {
  const url = process.env.DATABASE_URL;
  if (!url) throw new Error("Set DATABASE_URL to a PostgreSQL server for these tests.");
  const name = `redline_test_${process.pid}`;
  const admin = new Client({ connectionString: url });
  await admin.connect();
  await admin.query(`DROP DATABASE IF EXISTS ${name}`);
  await admin.query(`CREATE DATABASE ${name}`);
  await admin.end();
  const own = new URL(url);
  own.pathname = `/${name}`;
  process.env.DATABASE_URL = own.href;
  const c = new Client({ connectionString: own.href });
  await c.connect();
  await c.query(readFileSync(new URL("../prisma/migrations/0001_init/migration.sql", import.meta.url), "utf8"));
  await c.end();
}
