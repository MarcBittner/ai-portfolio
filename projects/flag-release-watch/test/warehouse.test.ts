import assert from "node:assert/strict";
import { test } from "node:test";
import { Client, types } from "pg";
import { conformance, fixture, runHere } from "../src/conformance";
import { DIALECTS, dialect } from "../src/dialects";
import { healthSql, p95Sql, seriesSql } from "../src/queries";
import { SCHEMA } from "../src/warehouse";

test("SQLite passes every conformance check", async () => {
  const failed = (await runHere()).filter((c) => !c.passed);
  assert.deepEqual(failed, []);
});

test("Postgres passes the same checks", { skip: !process.env.DATABASE_URL && "DATABASE_URL not set" }, async () => {
  types.setTypeParser(20, Number);
  const db = new Client({ connectionString: process.env.DATABASE_URL });
  await db.connect();
  try {
    await db.query(SCHEMA.replace("CREATE TABLE", "CREATE TEMP TABLE"));
    for (const e of fixture()) {
      await db.query("INSERT INTO events VALUES ($1,$2,$3,$4,$5,$6)", [e.ts, e.user_id, e.flag_key, e.variation, e.name, e.value]);
    }
    const checks = await conformance(dialect("postgres"), async (sql) => (await db.query(sql)).rows);
    assert.deepEqual(checks.filter((c) => !c.passed), []);
  } finally {
    await db.end();
  }
});

test("each warehouse gets its own spelling of the quirky parts", () => {
  const sql = (id: string) => [healthSql, p95Sql].map((f) => f(dialect(id), "new-checkout", 1000)).join("\n") + seriesSql(dialect(id), "new-checkout", 1000, 5000);
  const expected: Record<string, RegExp[]> = {
    sqlite: [/CUME_DIST/, /AS REAL/],
    postgres: [/FILTER \(WHERE/, /PERCENTILE_DISC/, /DOUBLE PRECISION/],
    bigquery: [/SAFE_DIVIDE/, /DIV\(ts - 1000, 5000\)/, /APPROX_QUANTILES/, /`analytics\.events`/],
    snowflake: [/DIV0NULL/, /FLOOR\(/, /COUNT_IF/],
    presto: [/AS DOUBLE\)/, /APPROX_PERCENTILE/],
    clickhouse: [/intDiv\(/, /countIf\(/, /quantileExact/],
    mysql: [/\) DIV 5000/, /CUME_DIST/],
  };
  assert.deepEqual(Object.keys(expected).sort(), DIALECTS.map((d) => d.id).sort());
  for (const [id, patterns] of Object.entries(expected)) for (const p of patterns) assert.match(sql(id), p, id);
});

test("values that could carry SQL are refused", () => {
  assert.throws(() => healthSql(dialect("postgres"), "x' OR 1=1 --", 0), RangeError);
  assert.throws(() => p95Sql(dialect("postgres"), "f", 1.5), RangeError);
});
