import { afterAll, beforeAll, describe, expect, it } from "vitest";
import pg from "pg";
import { Engine, verdictOf } from "../src/engine/engine.js";
import type { Job } from "../src/engine/types.js";

// Every count below was worked out on paper before the engine existed.
// Counter handler: S (read), U (write read+1), C (commit). 6 steps give 20 orders.
// U2 waits for C1 once U1 is done, so the 3 orders with U1 U2 C2 C1 cannot happen, nor their 3 mirrors: 14.
// The count is right only when the second read comes after the first commit: 2 orders. 12 lose an update.
const counter = (read: string, level = ""): Job => ({
  code: `export async function handle(db, input) {
    return db.transaction(${level}async (tx) => {
      const [row] = await tx.query("${read}", [1]);
      await tx.query("UPDATE counter SET n = $1 WHERE id = $2", [row.n + 1, 1]);
      return { status: 200 };
    });
  }`,
  setup: "CREATE TABLE counter (id int PRIMARY KEY, n int NOT NULL); INSERT INTO counter VALUES (1, 0);",
  rules: "-- Each answered request is counted\nSELECT n FROM counter WHERE n <> (SELECT count(*) FROM answers WHERE status = 200)",
  a: { requestId: "r1" },
  b: { requestId: "r2" },
});
const READ = "SELECT n FROM counter WHERE id = $1";

let engine: Engine;
beforeAll(async () => { engine = await Engine.start(process.env.DATABASE_URL!, 3); });
afterAll(() => engine.stop());

describe("every order of two requests", () => {
  it("finds the 12 lost updates among the 14 possible orders", async () => {
    const { alone, together, twice } = (await engine.check(counter(READ))).modes;
    expect(alone).toMatchObject({ orders: 1, broken: 0 });
    expect(together).toMatchObject({ orders: 14, broken: 12, complete: true, errors: 0 });
    // Twice the same request: half of them, because the other half are mirror images.
    expect(twice).toMatchObject({ orders: 7, broken: 6 });
    expect(together.example!.log.filter((l) => l.kind === "step").map((l) => l.who).join("")).toMatch(/^AB/);
  });

  it("leaves 6 orders and no failure once the row is locked, and somebody waits in 4", async () => {
    const { together } = (await engine.check(counter(`${READ} FOR UPDATE`))).modes;
    expect(together).toMatchObject({ orders: 6, broken: 0, waits: 4, errors: 0 });
  });

  it("reports a serialization failure as an error to the caller, not as a broken rule", async () => {
    const r = await engine.check(counter(READ, '"SERIALIZABLE", '));
    expect(r.modes.together).toMatchObject({ orders: 14, broken: 0, errors: 12 });
    expect(verdictOf([r.modes.alone, r.modes.together])).toBe("errors");
    // Dead after the commit, the request had counted already, and the second sending counts again: 1 of S, U, C.
    expect(r.modes.resent).toMatchObject({ orders: 3, broken: 1 });
  });

  it("sees two requests that lock in opposite order deadlock, and lets PostgreSQL end it", async () => {
    const r = await engine.check({
      ...counter(READ),
      code: `export async function handle(db, input) {
        return db.transaction(async (tx) => {
          await tx.query("UPDATE counter SET n = n + 1 WHERE id = $1", [input.first]);
          await tx.query("UPDATE counter SET n = n + 1 WHERE id = $1", [3 - input.first]);
          return { status: 200 };
        });
      }`,
      setup: "CREATE TABLE counter (id int PRIMARY KEY, n int NOT NULL); INSERT INTO counter VALUES (1, 0), (2, 0);",
      a: { first: 1 }, b: { first: 2 },
    });
    expect(r.modes.together.errors).toBeGreaterThan(0);
    expect(r.modes.together.broken).toBe(0);
    expect(r.modes.together.errorCodes).toEqual(["40P01"]);
  });

  it("does not find write skew under repeatable read harmless", async () => {
    const skew = (level: string): Job => ({
      code: `export async function handle(db, input) {
        return db.transaction("${level}", async (tx) => {
          const [{ n }] = await tx.query("SELECT count(*)::int AS n FROM duty WHERE present");
          if (n < 2) return { status: 409 };
          await tx.query("UPDATE duty SET present = false WHERE who = $1", [input.who]);
          return { status: 200 };
        });
      }`,
      setup: "CREATE TABLE duty (who text PRIMARY KEY, present boolean NOT NULL); INSERT INTO duty VALUES ('x', true), ('y', true);",
      rules: "-- Someone is present\nSELECT 'nobody' WHERE NOT EXISTS (SELECT 1 FROM duty WHERE present)",
      a: { who: "x" }, b: { who: "y" },
    });
    // S1 and S2 both before either commit: 20 orders minus the two serial ones and the ones where a read follows a commit.
    // Commit-first orders: S1 U1 C1 before S2 is 1, mirrored 1. No lock is shared, so 20 orders, 18 broken.
    expect((await engine.check(skew("REPEATABLE READ"))).modes.together).toMatchObject({ orders: 20, broken: 18 });
    expect((await engine.check(skew("SERIALIZABLE"))).modes.together).toMatchObject({ orders: 20, broken: 0 });
  });
});

describe("the server dies half way", () => {
  const pay = (body: string): Job => ({
    code: `export async function handle(db, input, outside) {
      return db.transaction(async (tx) => {
        await tx.query("SELECT id FROM bill WHERE id = 1 FOR UPDATE");
        const done = await tx.query("SELECT id FROM paid WHERE bill = 1");
        if (done.length) return { status: 200 };
        await outside.call("pay", ${body});
        await tx.query("INSERT INTO paid (bill) VALUES (1)");
        return { status: 201 };
      });
    }`,
    setup: "CREATE TABLE bill (id int PRIMARY KEY); INSERT INTO bill VALUES (1); CREATE TABLE paid (id serial PRIMARY KEY, bill int);",
    rules: "-- Money moves once\nSELECT count(*) FROM outside_calls HAVING count(*) > 1;\n-- Paid in the end\nSELECT 1 WHERE NOT EXISTS (SELECT 1 FROM paid)",
    a: { requestId: "r1" }, b: { requestId: "r2" },
  });

  // Steps: lock, look, pay, insert, commit. Dead after "pay" or "insert" the money is gone and the row is not: 2 of 5.
  it("pays twice when it dies between the outside call and the commit", async () => {
    const r = await engine.check(pay("{ amount: 5 }"));
    expect(r.modes.together.broken).toBe(0);
    expect(r.modes.resent).toMatchObject({ orders: 5, broken: 2 });
    expect(r.verdict).toBe("broken");
    expect(r.modes.resent.example!.log.some((l) => l.kind === "dies")).toBe(true);
  });

  it("pays once when the outside call carries a key", async () => {
    const r = await engine.check(pay('{ key: "bill-1", amount: 5 }'));
    expect(r.modes.resent).toMatchObject({ orders: 5, broken: 0 });
    expect(r.verdict).toBe("holds");
  });
});

describe("what visitors can send", () => {
  const job = counter(READ);
  const refuse = (change: Partial<Job>) => engine.check({ ...job, ...change }).then(() => "accepted", (e: Error) => e.message);

  it.each([
    [{ setup: "" }, /table/i],
    [{ setup: "CREATE TABLE x (" }, /syntax error/i],
    [{ setup: "COPY t FROM PROGRAM 'id'" }, /not allowed/i],
    [{ setup: "CREATE EXTENSION dblink" }, /not allowed/i],
    [{ rules: "" }, /rule/i],
    [{ rules: "-- r\nSELECT pg_read_file('/etc/passwd')" }, /pg_read_file.*not allowed/i],
    [{ rules: "-- r\nSELECT * FROM pg_catalog.pg_authid" }, /not allowed/i],
    [{ rules: "-- r\nDELETE FROM counter" }, /SELECT/],
    [{ code: "" }, /export/i],
    [{ code: "export const a = 1" }, /export/i],
    [{ code: "export async function handle( {" }, /line 1/i],
    [{ code: "import fs from 'fs'; export async function handle() {}" }, /import/i],
    [{ code: "export async function handle() { while (true) {} }" }, /too long/i],
    [{ code: "export async function handle() { await new Promise(() => {}) }" }, /never answers/i],
    [{ code: "export async function handle(db) { for (;;) await db.query('SELECT 1') }" }, /more than 40/i],
    [{ code: "export async function handle() { return { status: 99999999999 } }" }, /status must be a whole number from 100 to 599/i],
    [{ code: "export async function handle() { return { status: 200, text: '\\u0000' } }" }, /answer cannot be stored/i],
    [{ code: "export async function handle() { return { text: 'x'.repeat(20000) } }" }, /answer is longer than 10,000/i],
    [{ setup: "CREATE TABLE counter (id int, n int, old int); INSERT INTO counter VALUES (1, 0, 0); ALTER TABLE counter DROP COLUMN old" }, /Tables and rows: .*INSERT/i],
  ])("refuses %o with a plain reason", async (change, reason) => {
    expect(await refuse(change)).toMatch(reason);
  });

  it("keeps the handler away from the server", async () => {
    const r = await engine.check({ ...job, code: "export async function handle() { return { status: 200, seen: typeof process + typeof require + typeof fetch } }" });
    expect(r.modes.alone.example!.answers[0].body).toMatchObject({ seen: "undefinedundefinedundefined" });
  });

  it("turns forbidden SQL inside a handler into a refusal, not an answer", async () => {
    expect(await refuse({ code: `export async function handle(db) { return db.query("SELECT pg_sleep(10)") }` })).toMatch(/pg_sleep.*not allowed/i);
  });

  it("runs two checks at the same time without mixing them", async () => {
    const [x, y] = await Promise.all([engine.check(counter(READ)), engine.check(counter(`${READ} FOR UPDATE`))]);
    expect([x.modes.together.broken, y.modes.together.broken]).toEqual([12, 0]);
  });

  // Ten million rows: the first 200 are enough to refuse, so the server never holds the rest.
  const ROWS = "SELECT 1 AS n FROM " + "abcdefg".split("").map((t) => `(VALUES (1),(2),(3),(4),(5),(6),(7),(8),(9),(10)) ${t}(x)`).join(", ");
  it("stops a query of the handler that returns too much, and the lane goes on", async () => {
    const started = Date.now();
    expect(await refuse({ code: `export async function handle(db) { return db.query("${ROWS}") }` })).toMatch(/more than 200 rows/);
    expect(Date.now() - started).toBeLessThan(2500);
    expect((await engine.check(counter(READ))).modes.together.broken).toBe(12);
  });

  it("reads only the first rows a rule returns", async () => {
    const r = await engine.check({ ...job, rules: `-- too many\n${ROWS}` });
    expect(r.modes.alone.example!.broken).toMatchObject([{ rule: "too many", rows: [{ n: 1 }, { n: 1 }, { n: 1 }] }]);
  });

  it("tells the caller when an answer cannot be written as JSON", async () => {
    const r = await engine.check({ ...job, code: "export async function handle() { return { n: 5n } }" });
    expect(r.modes.alone.example!.answers[0]).toMatchObject({ status: 500, body: { message: expect.stringMatching(/BigInt/i) } });
  });

  // One lane, so that a connection left dead by one visitor would be the next visitor's.
  it("gives the next visitor right numbers after forty refused handlers", async () => {
    const one = await Engine.start(process.env.DATABASE_URL!, 1);
    const bad = `export async function handle(db) { await db.query("SELECT 1 AS n"); return db.query("${ROWS}") }`;
    for (let i = 0; i < 40; i++) {
      await one.check({ ...job, code: i % 2 ? bad : "export async function handle(db) { await db.query('SELECT 1'); while (true) {} }" }, ["alone"]).catch(() => {});
      expect((await one.check(counter(READ))).modes.together).toMatchObject({ orders: 14, broken: 12, errors: 0 });
    }
    await one.stop();
  });

  it("connects again after the database has dropped its connections", async () => {
    const one = await Engine.start(process.env.DATABASE_URL!, 1);
    const admin = new pg.Client(process.env.DATABASE_URL);
    await admin.connect();
    await admin.query("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE usename = $1", [(one as any).lanes[0].name]);
    await admin.end();
    await new Promise((ok) => setTimeout(ok, 200));
    expect((await one.check(counter(READ))).modes.together).toMatchObject({ orders: 14, broken: 12, errors: 0 });
    await one.stop();
  });

  it("goes on after a refused handler", async () => {
    await refuse({ code: "export async function handle() { while (true) {} }" });
    expect((await engine.check(counter(READ))).modes.together.broken).toBe(12);
  });
});
