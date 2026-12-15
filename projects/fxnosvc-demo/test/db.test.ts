import { test } from "node:test";
import assert from "node:assert/strict";
import pg from "pg";

test("insert and read a row", async () => {
  const c = new pg.Client({ connectionString: process.env.DATABASE_URL });
  await c.connect();
  await c.query("create table if not exists t (id serial primary key, v text)");
  await c.query("insert into t (v) values ($1)", ["hello"]);
  const r = await c.query("select v from t where v = $1", ["hello"]);
  assert.equal(r.rows[0].v, "hello");
  await c.end();
});
