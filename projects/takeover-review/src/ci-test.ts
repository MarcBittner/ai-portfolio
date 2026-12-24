import { PLATFORM, SESSION } from "./core/load.ts";
import type { Result } from "./core/types.ts";

/**
 * A test that builds the same two customers from the app's migrations and repeats every attempt that ran.
 * It needs only Node and PGlite, and it reads the migrations and the server queries from the repository it lies in.
 */
export function writeCiTest(r: Result): string {
  const attempts = r.objects.flatMap((object) => Object.entries(object.cells)
    .filter(([key, cell]) => cell.sql && (cell.state === "reached" || cell.state === "apart") && (key.startsWith("anon") || key.startsWith("member")))
    .map(([key, cell]) => ({ name: `${object.kind} ${object.name}: ${key.replace(".", " ")}`, as: key.split(".")[0], setup: cell.setup, sql: cell.sql, own: key === "member.read" ? cell.own?.seen ?? 0 : 0 })));
  const cast = (value: string | null, type: string): string => (value === null ? "null" : `'${value.replaceAll("'", "''")}'::${type}`);
  const session = Object.fromEntries(r.queries.flatMap((q) => q.values).filter((v) => v.origin === "session" && v.used).map((v) => [v.expression, cast(v.used, v.type)]));
  const queries = r.queries.filter((q) => (q.state === "reached" || q.state === "apart") && q.values.length).map((q) => ({
    file: q.file, starts: q.text.replace(/\$\d+[\s\S]*/, "").trim(), values: { ...session, ...Object.fromEntries(q.values.map((v) => [v.expression, cast(v.used, v.type)])) },
  }));
  const label = r.owner?.label ?? "Customer";
  const data = (value: unknown): string => JSON.stringify(value, null, 1);
  return `// Tenant isolation test, written by takeover-review.
// Can ${label} A reach a row of ${label} B? Run it from the root of the repository:
//   npm install --save-dev @electric-sql/pglite
//   node --test tenant-isolation.test.mjs
import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { before, test } from "node:test";
import { PGlite } from "@electric-sql/pglite";
import { citext } from "@electric-sql/pglite/contrib/citext";
import { pg_trgm } from "@electric-sql/pglite/contrib/pg_trgm";
import { pgcrypto } from "@electric-sql/pglite/contrib/pgcrypto";
import { uuid_ossp } from "@electric-sql/pglite/contrib/uuid_ossp";

const PLATFORM = ${data(PLATFORM)};
const SESSION = ${data(SESSION)};
const KNOWN = ${data(r.migrations)};
const SEED = ${data(r.seed)};
const SIGN_IN = ${data(r.signIn)};
// Values that only ${label} B's rows hold.
const MARKS = new Set(${data(r.marks)});
const ATTEMPTS = ${data(attempts)};
const QUERIES = ${data(queries)};

const LONG = [...MARKS].filter((mark) => mark.length >= 8 && /\\D/.test(mark));
const raw = { parsers: new Proxy({}, { get: () => (value) => value }) };
const foreign = (row) => Object.values(row).some((v) => v !== null && (MARKS.has(v) || LONG.some((mark) => v.includes(mark))));
let db;

/** New migrations count too: every .sql file beside the known ones is loaded. */
function migrations() {
  if (KNOWN.length === 1) return KNOWN;
  const last = KNOWN[0].split("/").at(-1);
  if (last === "migration.sql") {
    const root = dirname(dirname(KNOWN[0]));
    return readdirSync(root).sort().map((name) => join(root, name, last)).filter(existsSync);
  }
  return readdirSync(dirname(KNOWN[0])).filter((name) => name.endsWith(".sql")).sort().map((name) => join(dirname(KNOWN[0]), name));
}

async function rows(sql) {
  const reply = await db.query(sql, [], raw);
  assert.ok(reply.command, "Postgres stopped working");
  return reply.rows;
}

async function snapshot() {
  const tables = await rows("select format('%I.%I', schemaname, tablename) as name from pg_tables where schemaname not in ('pg_catalog', 'information_schema')");
  const all = [];
  for (const { name } of tables) {
    for (const row of await rows(\`select xmin::text as version, t.* from \${name} t\`)) if (foreign(row)) all.push(name + JSON.stringify(row));
  }
  return all.sort();
}

/** Runs one statement, then reports rows of ${label} B that came back or changed. Everything is rolled back. */
async function reach(setup, signIn, sql) {
  await rows("begin");
  try {
    for (const step of setup) await rows(step);
    const was = await snapshot();
    for (const step of signIn) await rows(step);
    let back;
    try {
      back = await rows(sql);
    } catch (error) {
      if (/^42(P01|703|883)$/.test(error.code)) throw new Error("The schema changed, so this attempt says nothing: " + error.message + ". Run the review again.");
      return { back: [], hits: [] };
    }
    await rows("reset role");
    const now = await snapshot();
    const changed = [...now.filter((row) => !was.includes(row)), ...was.filter((row) => !now.includes(row))];
    return { back, hits: [...back.filter(foreign).map((row) => JSON.stringify(row)), ...changed] };
  } finally {
    await rows("rollback");
  }
}

before(async () => {
  db = await PGlite.create({ extensions: { citext, pg_trgm, pgcrypto, uuid_ossp } });
  await db.exec(PLATFORM);
  for (const file of migrations()) {
    await db.exec(SESSION);
    await db.exec(readFileSync(file, "utf8"));
  }
  await db.exec(SESSION);
  await rows("begin");
  for (const sql of SEED) await rows(sql);
  await rows("commit");
});

for (const { name, as, setup, sql, own } of ATTEMPTS) {
  test(name, async () => {
    const { back, hits } = await reach(setup, SIGN_IN[as], sql);
    assert.deepEqual(hits, [], "${label} A reached rows of ${label} B");
    if (own) assert.ok(back.length >= own, "${label} A no longer sees its own rows");
  });
}

for (const { file, starts, values } of QUERIES) {
  test(\`query in \${file}: \${starts.replace(/\\s+/g, " ").slice(0, 60)}\`, async () => {
    const found = [...readFileSync(file, "utf8").matchAll(/\\bsql(?:<[^\`]*>)?\`([^\`]*)\`/g)].map((m) => m[1]).filter((text) => text.trim().startsWith(starts));
    assert.ok(found.length, "The query is gone. Run the review again.");
    for (const text of found) {
      const sql = text.replace(/\\$\\{([^}]*)\\}/g, (_, name) => {
        assert.ok(name.trim() in values, \`No value is known for \${name}. Run the review again.\`);
        return values[name.trim()];
      });
      assert.deepEqual((await reach([], [], sql)).hits, [], "The server handed out rows of ${label} B");
    }
  });
}
`;
}
