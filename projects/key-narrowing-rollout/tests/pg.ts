import { randomBytes } from "node:crypto";
import pg from "pg";
import { appUrl, migrate, pool } from "../src/db.ts";

const BASE = process.env.DATABASE_URL ?? "postgres://postgres:postgres@127.0.0.1:55432/app";
/** A new database for one test file, with the tables, seen as the owner and as the application's role. */
export async function freshDatabase() {
  const name = `t_${randomBytes(6).toString("hex")}`, admin = new pg.Client({ connectionString: BASE });
  await admin.connect();
  await admin.query(`create database ${name}`);
  const u = new URL(BASE); u.pathname = `/${name}`;
  const ownerUrl = u.toString();
  await migrate(ownerUrl);
  const owner = pool(ownerUrl, 2), app = pool(appUrl(ownerUrl), 6);
  return { ownerUrl, appUrl: appUrl(ownerUrl), owner, app, async drop() { await owner.end(); await app.end(); await admin.query(`drop database ${name} with (force)`); await admin.end(); } };
}
