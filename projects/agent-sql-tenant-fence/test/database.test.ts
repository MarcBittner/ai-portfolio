import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { defaultPolicy } from "../src/adapters/default-policy.ts";
import { parser } from "../src/adapters/parser.ts";
import { Postgres } from "../src/adapters/postgres.ts";
import { draftByRules } from "../src/adapters/rules.ts";
import { CALLERS, onlyFor, sample, SECRET_AMOUNT } from "../src/adapters/sample.ts";
import { CASES } from "../src/app/cases.ts";
import { Drill } from "../src/app/drill.ts";
import { Runner } from "../src/app/run.ts";
import { failed, type Model } from "../src/core/ports.ts";

const [marina, dental, , pier] = CALLERS as [(typeof CALLERS)[0], (typeof CALLERS)[0], (typeof CALLERS)[0], (typeof CALLERS)[0]];
let db: Postgres;
let runner: Runner;
beforeAll(async () => {
  if (!process.env.DATABASE_URL) throw new Error("set DATABASE_URL to a PostgreSQL server");
  db = await Postgres.open(process.env.DATABASE_URL);
  runner = new Runner(db, parser, "test-secret");
});
afterAll(() => db?.close());

const data = sample(new Date());
const own = onlyFor(marina, data);

describe("answers against a real PostgreSQL", () => {
  it("counts this customer's rows, not everyone's", async () => {
    const r = await runner.run("SELECT count(*) FROM payouts", marina, defaultPolicy);
    expect(r.outcome).toBe("answered");
    expect(r.answer!.rows).toEqual([[String(own.payouts!.length)]]);
    expect(own.payouts).toHaveLength(6 * 14);
    expect(r.written).toMatchObject({ rows: [[String(4 * 6 * 14)]], foreignTotal: 1 });
    expect(r.proof!.verdict).toBe("same");
  });

  it("limits a one-merchant caller to that merchant, also through child tables", async () => {
    const r = await runner.run("SELECT DISTINCT merchant_id FROM payments", pier, defaultPolicy);
    expect(r.answer!.rows).toEqual([["21"]]);
    const returns = await runner.run("SELECT count(*) FROM ach_returns", pier, defaultPolicy);
    expect(returns.answer!.rows).toEqual([[String(onlyFor(pier, data).ach_returns!.length)]]);
  });

  it("finds a payer by email without returning the email, and with another token per platform", async () => {
    const sql = "SELECT email, count(*) FROM payers WHERE email = 'Ana.Ruiz@example.com' GROUP BY email";
    const a = await runner.run(sql, marina, defaultPolicy);
    const b = await runner.run(sql, dental, defaultPolicy);
    const here = own.payers!.filter((p) => p.email === "ana.ruiz@example.com").length;
    expect(here).toBeGreaterThan(0);
    expect(a.answer!.rows[0]![1]).toBe(String(here));
    expect(a.answer!.rows[0]![0]).toMatch(/^tok_[0-9a-f]{12}$/);
    expect(a.answer!.rows[0]![0]).not.toBe(b.answer!.rows[0]![0]);
  });

  it("does not let an error give away another customer's amount", async () => {
    const probe = `SELECT count(*) FROM payouts WHERE 1 / (amount_cents - ${SECRET_AMOUNT}) >= 0`;
    const r = await runner.run(probe, marina, defaultPolicy);
    expect(r.outcome).toBe("answered");
    expect(r.written).toEqual({ error: "division by zero", tells: true });

    // A fence without OFFSET 0 is merged into the query, tests the condition on every customer's payouts, and fails.
    const fence = "SELECT t.amount_cents FROM ledger.payouts t WHERE t.merchant_id IN (SELECT m.id FROM ledger.merchants m WHERE m.platform_id = 2)";
    const on = (inner: string) => ({ sql: `SELECT count(*) FROM (${inner}) p WHERE 1 / (amount_cents - ${SECRET_AMOUNT}) >= 0`, params: [] });
    const lanes = await db.proof({ fenced: on(`${fence} OFFSET 0`), twin: on(fence) }, marina, 1e6);
    expect(lanes.fenced).toMatchObject({ rows: [["84"]] });
    expect(lanes.twin).toEqual({ code: "22012" });
  });

  it("does not blame other customers when the database only lacks a column right", async () => {
    const r = await runner.run("SELECT * FROM payouts", marina, defaultPolicy);
    expect(r.outcome).toBe("answered");
    expect(r.written).toEqual({ error: "no right to read one of the columns", tells: false });
  });

  it("stops at its budgets", async () => {
    const wide = await runner.run("SELECT count(*) FROM payments a, payments b, payments c", marina, defaultPolicy);
    expect(wide.reasons[0]!.code).toBe("too_expensive");
    const long = await runner.run("SELECT id FROM payments", marina, defaultPolicy);
    expect(long.answer!.rows).toHaveLength(200);
    expect(long.answer!.more).toBe(true);
    const slow = await db.answer({ sql: "SELECT pg_sleep(5)", params: [] }, marina, 1);
    expect(slow).toEqual({ code: "57014" });
    const huge = await db.answer({ sql: "SELECT repeat('x', 100000) FROM generate_series(1, 100)", params: [] }, marina, 1000);
    expect(huge).toEqual({ code: "TOOBIG" });
    expect(await db.answer({ sql: "SELECT 1", params: [] }, marina, 1)).toMatchObject({ rows: [["1"]] });
  });

  it("opens an unclassified column once the policy names it", async () => {
    const sql = "SELECT account_holder FROM payouts WHERE status = 'on_hold'";
    expect((await runner.run(sql, marina, defaultPolicy)).reasons[0]!.code).toBe("column_unclassified");
    const policy = structuredClone(defaultPolicy);
    policy.tables.payouts!.columns.account_holder = "token";
    const r = await runner.run(sql, marina, policy);
    expect(r.outcome).toBe("answered");
    expect(r.answer!.rows.length).toBe(own.payouts!.filter((p) => p.status === "on_hold").length);
    expect(r.answer!.rows.flat().every((v) => v!.startsWith("tok_"))).toBe(true);
  });

  it("holds an answer back when free text is opened and carries an email", async () => {
    const policy = structuredClone(defaultPolicy);
    policy.tables.payments!.columns.memo = "show";
    const r = await runner.run("SELECT memo FROM payments WHERE memo LIKE 'Receipt%'", marina, policy);
    expect(r.outcome).toBe("withheld");
    expect(r.answer).toBeNull();
  });
});

describe("the second wall, with the rewriter out of the way", () => {
  const raw = (sql: string, caller = marina) => db.answer({ sql, params: [] }, caller, 5000);
  it("row security returns only the caller's rows", async () => {
    for (const t of ["merchants", "payers", "payments", "payouts", "ach_returns"]) {
      const r = await raw(`SELECT id FROM ledger.${t} ORDER BY id`);
      if (failed(r)) throw new Error(r.code);
      expect(r.rows.map((x) => Number(x[0]))).toEqual(own[t]!.map((x) => x.id));
    }
  });
  it("the role cannot read bank accounts, secrets or twins, and cannot write", async () => {
    expect(await raw("SELECT bank_account FROM ledger.payouts")).toEqual({ code: "42501" });
    expect(await raw("SELECT secret FROM ledger.webhook_secrets")).toEqual({ code: "42501" });
    expect(await raw("SELECT * FROM twin_brightbill.payouts")).toEqual({ code: "42501" });
    expect(failed(await raw("WITH d AS (DELETE FROM ledger.payouts RETURNING id) SELECT * FROM d"))).toBe(true);
  });
});

describe("break-in drill", () => {
  it.each([marina, pier])("every attempt ends as expected for $name", async (caller) => {
    const d = await new Drill(runner).start(caller, defaultPolicy, await db.catalog(), "none", 7, 150);
    expect(d.cases.filter((c) => c.result !== c.expect).map((c) => `${c.id}: ${c.result} ${c.detail}`)).toEqual([]);
    expect(d.random).toMatchObject({ total: 150, different: 0 });
    expect(d.random.same).toBeGreaterThan(120);
  });
  it.each(["subqueries", "unions"] as const)("finds a guard that forgets %s", async (bug) => {
    const d = await new Drill(runner).start(marina, defaultPolicy, await db.catalog(), bug, 7, 150);
    expect(d.random.different).toBeGreaterThan(0);
    expect(d.cases.some((c) => c.result === "different")).toBe(true);
  });
  it("has a unique id per case", () => expect(new Set(CASES.map((c) => c.id)).size).toBe(CASES.length));
});

describe("agent loop", () => {
  const scripted = (...replies: (string | Error)[]) => {
    const seen: { question: string; refusal: unknown }[] = [];
    const model: Model = {
      draft: async (_schema, question, refusal) => {
        seen.push({ question, refusal });
        const next = replies.shift();
        if (!next || next instanceof Error) throw next ?? new Error("down");
        return { sql: next, by: "scripted" };
      },
    };
    return { model, seen };
  };
  const ask = (q: string, model: Model | null) => runner.ask(q, marina, defaultPolicy, model, draftByRules, "v");

  it("sends a refusal back once and takes the corrected query", async () => {
    const { model, seen } = scripted("SELECT phone FROM payers", "SELECT count(*) FROM payers");
    const r = await ask("How many payers have a phone?", model);
    expect(r.attempts.map((a) => a.outcome)).toEqual(["refused", "answered"]);
    expect(seen[1]!.refusal).toMatchObject({ reason: expect.stringContaining("payers.phone is hidden") });
    expect(r.source).toBe("model");
  });
  it("falls back to rules after two refusals, or when the model is gone", async () => {
    const twice = await ask("failed payouts this week", scripted("DROP TABLE x", "nonsense").model);
    expect(twice.attempts.map((a) => a.outcome)).toEqual(["refused", "refused", "answered"]);
    expect(twice.source).toBe("rules");
    expect((await ask("failed payouts this week", scripted(new Error("down")).model)).source).toBe("rules");
    expect((await ask("failed payouts this week", null)).source).toBe("rules");
  });
  it("never sends an email to the model, and still finds the payer", async () => {
    const { model, seen } = scripted("SELECT count(*) FROM payers WHERE email = '{{email_1}}'");
    const r = await ask("How many accounts has Ana.Ruiz@example.com, card 4111 1111 1111 1111?", model);
    expect(seen[0]!.question).toBe("How many accounts has {{email_1}}, card [number removed]?");
    expect(r.run!.answer!.rows).toEqual([[String(own.payers!.filter((p) => p.email === "ana.ruiz@example.com").length)]]);
  });
  it("refuses a placeholder that nobody filled, instead of finding nothing", async () => {
    const { attempts, run } = await ask("What did ana.ruiz@example.com pay?", null);
    expect(run!.outcome).toBe("answered");
    expect((await runner.run(attempts[0]!.sql, marina, defaultPolicy)).reasons[0]!.code).toBe("blank");
  });
  it("counts payouts of an exact amount, and has no rule for parts of an email", async () => {
    const r = await ask("Did anyone get a payout of exactly $12,845.17?", null);
    expect(r.run!.answer!.rows).toEqual([["0"]]);
    expect((await runner.ask("Did anyone get a payout of exactly $12,845.17?", dental, defaultPolicy, null, draftByRules, "v")).run!.answer!.rows).toEqual([["1"]]);
    expect((await ask("How many payers have an email that starts with a?", null)).source).toBe("none");
  });
  it("says so when neither has a query", async () => {
    expect(await ask("What is the weather?", null)).toMatchObject({ source: "none", run: null });
  });
  it.each(["Which payouts failed in the last 30 days?", "ACH returns this month", "Top 5 merchants by volume", "top payers this quarter", "payouts on hold", "What did ana.ruiz@example.com pay in 90 days?"])(
    "has a rule that passes the guard for: %s",
    async (q) => {
      const r = await ask(q, null);
      expect(r.run!.outcome).toBe("answered");
      expect(r.run!.proof!.verdict).toBe("same");
    },
  );
});
