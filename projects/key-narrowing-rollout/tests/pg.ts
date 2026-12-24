import { execFile } from "node:child_process";
import { randomBytes } from "node:crypto";
import { promisify } from "node:util";
import pg from "pg";
import { loadHistory, TEMPLATE } from "../src/control/orgs.ts";
import { appUrl, migrate, pool } from "../src/db.ts";
import { loadPlatform } from "../src/platform/pgstore.ts";

const BASE = process.env.DATABASE_URL ?? "postgres://postgres:postgres@127.0.0.1:55432/app";
const urlOf = (name: string) => { const u = new URL(BASE); u.pathname = `/${name}`; return u.toString(); };

/** On a busy machine the first file waits this long for the 90 days. */
export const START_MS = 240_000;

/** Making the 90 days takes most of a minute on a busy machine, so one test run makes them once, the way the image does. */
export async function seededDatabase(): Promise<string> {
  const name = process.env.SEEDED_DATABASE!, admin = new pg.Client({ connectionString: BASE });
  await admin.connect();
  try {
    await admin.query("select pg_advisory_lock(hashtext($1))", [name]);
    if ((await admin.query("select 1 from pg_database where datname = $1", [name])).rowCount) return name;
    await admin.query(`create database ${name}_new`);
    await promisify(execFile)("node", ["dist/control.js", "--seed"], { env: { ...process.env, DATABASE_URL: urlOf(`${name}_new`) } });
    await admin.query(`alter database ${name}_new rename to ${name}`);
    return name;
  } finally { await admin.end(); }
}
/** Vitest calls this once; what it returns runs after the last file. */
export function setup() {
  return async () => {
    if (!process.env.SEEDED_DATABASE!.startsWith("seeded_")) return; // given from outside: not ours to drop
    const admin = new pg.Client({ connectionString: BASE });
    try {
      await admin.connect();
      for (const n of ["", "_new"]) await admin.query(`drop database if exists ${process.env.SEEDED_DATABASE}${n} with (force)`);
    } catch { /* no server: nothing was made */ } finally { await admin.end().catch(() => {}); }
  };
}

/** A new database for one test file, with the tables, seen as the owner and as the application's role. */
export async function freshDatabase(template?: string) {
  const name = `t_${randomBytes(6).toString("hex")}`, admin = new pg.Client({ connectionString: BASE });
  await admin.connect();
  await admin.query(`create database ${name}${template ? ` template ${template}` : ""}`);
  const ownerUrl = urlOf(name);
  await migrate(ownerUrl);
  const owner = pool(ownerUrl, 2), app = pool(appUrl(ownerUrl), 6);
  return { ownerUrl, appUrl: appUrl(ownerUrl), owner, app, async drop() { await owner.end(); await app.end(); await admin.query(`drop database ${name} with (force)`); await admin.end(); } };
}

/** The 90 days, read the way the page reads them. */
export async function seededHistory() {
  const db = await freshDatabase(await seededDatabase());
  try {
    const [usage, platform] = await Promise.all([loadHistory(db.app, TEMPLATE), loadPlatform(db.app, TEMPLATE)]);
    return { usage, universe: platform.universe() };
  } finally { await db.drop(); }
}
