import { describe, expect, it } from "vitest";
import { defaultPolicy } from "../src/adapters/default-policy.ts";
import { parser } from "../src/adapters/parser.ts";
import { guard, type GuardResult } from "../src/core/guard.ts";
import type { Policy } from "../src/core/policy.ts";
import { catalog, marina, oneMerchant, KEY } from "./fixtures.ts";

const run = (sql: string, policy: Policy = defaultPolicy, caller = marina): GuardResult => guard({ sql, policy, catalog, caller, tokenKey: KEY }, parser);
const flat = (s: string) => s.replace(/\s+/g, " ").replace(/\( /g, "(").replace(/ \)/g, ")").trim();
const ok = (sql: string, policy?: Policy, caller?: typeof marina) => {
  const r = run(sql, policy, caller);
  if (!r.ok) throw new Error(JSON.stringify(r.reasons));
  return { ...r, sql: flat(r.statement.sql) };
};
const refused = (sql: string, policy?: Policy, caller?: typeof marina) => {
  const r = run(sql, policy, caller);
  if (r.ok) throw new Error(`accepted: ${r.statement.sql}`);
  return r.reasons.map((x) => x.code);
};

describe("every table becomes one customer's rows", () => {
  it("fences a table that carries its platform id", () => {
    const r = ok("SELECT count(*) FROM payouts");
    expect(r.sql).toBe(
      "SELECT count(*) FROM (SELECT t.id, t.platform_id, t.merchant_id, t.amount_cents, t.status, t.failure_reason, t.arrival_on " +
        "FROM ledger.payouts AS t WHERE t.platform_id = CAST($1 AS int) OFFSET 0) AS payouts",
    );
    expect(r.statement.params).toEqual([2]);
  });

  it("reaches the platform through the parents when a table has no platform id", () => {
    expect(ok("SELECT r.code FROM ach_returns r").sql).toContain(
      "FROM ledger.ach_returns AS t WHERE t.payment_id IN (SELECT p.id FROM ledger.payments AS p WHERE p.platform_id = CAST($1 AS int)) OFFSET 0) AS r",
    );
  });

  it("adds the merchant list for a caller who may see only some merchants", () => {
    const r = ok("SELECT id FROM payouts", defaultPolicy, oneMerchant);
    expect(r.sql).toContain("t.platform_id = CAST($1 AS int) AND t.merchant_id = ANY (CAST($2 AS int[]))");
    expect(r.statement.params).toEqual([2, [21]]);
    expect(refused("SELECT name FROM platforms", defaultPolicy, oneMerchant)).toEqual(["no_merchant_key"]);
  });

  it.each([
    ["subquery in WHERE", "SELECT id FROM merchants WHERE id IN (SELECT merchant_id FROM payouts)", 2],
    ["subquery in SELECT", "SELECT (SELECT count(*) FROM payouts) FROM merchants", 2],
    ["both sides of UNION", "SELECT id FROM payouts UNION ALL SELECT id FROM payments", 2],
    ["CTE", "WITH x AS (SELECT * FROM payouts) SELECT * FROM x JOIN merchants m ON m.id = x.merchant_id", 2],
    ["lateral", "SELECT 1 FROM merchants m, LATERAL (SELECT 1 AS a FROM payouts p WHERE p.merchant_id = m.id) z", 2],
    ["ORDER BY and HAVING", "SELECT status FROM payouts GROUP BY status HAVING count(*) > (SELECT count(*) FROM payments) ORDER BY (SELECT max(id) FROM merchants)", 3],
    ["nested four deep", "SELECT * FROM (SELECT * FROM (SELECT * FROM (SELECT * FROM payouts) a) b) c", 1],
  ])("finds tables in a %s", (_name, sql, fences) => {
    expect(ok(sql).sql.match(/OFFSET 0/g)).toHaveLength(fences);
  });

  it("leaves shared reference data unfiltered and says so", () => {
    const r = ok("SELECT meaning FROM return_codes");
    expect(r.sql).not.toContain("$1");
    expect(r.changes.map((c) => c.kind)).toContain("shared");
  });
});

describe("names that try to hide a table", () => {
  it("refuses a CTE that takes the name of a real table", () => {
    expect(refused("WITH payouts AS (SELECT * FROM payouts) SELECT * FROM payouts")).toEqual(["cte_shadows_table"]);
    expect(refused("WITH webhook_secrets AS (SELECT 1) SELECT * FROM webhook_secrets")).toEqual(["cte_shadows_table"]);
  });
  it("does not let a CTE see itself or a later one", () => {
    expect(refused("WITH a AS (SELECT * FROM b), b AS (SELECT 1 AS x) SELECT * FROM a")).toEqual(["unknown_table"]);
    expect(refused("WITH a AS (SELECT * FROM a) SELECT * FROM a")).toEqual(["unknown_table"]);
  });
  it("refuses tables without a policy, system tables and other schemas", () => {
    expect(refused("SELECT secret FROM webhook_secrets")).toEqual(["unknown_table"]);
    expect(refused("SELECT * FROM pg_stat_activity")).toEqual(["unknown_table"]);
    expect(refused("SELECT * FROM twin_2.payouts")).toEqual(["other_schema"]);
    expect(refused('SELECT * FROM "Payouts"')).toEqual(["unknown_table"]);
  });
});

describe("the second check", () => {
  it.each(["subqueries", "unions"] as const)("catches a rewriter that forgets %s", async (plantedBug) => {
    const { verify } = await import("../src/core/verify.ts");
    const sql = "SELECT id FROM merchants WHERE id IN (SELECT merchant_id FROM payouts) UNION SELECT id FROM payments";
    const input = { sql, policy: defaultPolicy, catalog, caller: marina, tokenKey: KEY, plantedBug };
    const r = guard(input, parser);
    if (!r.ok) throw new Error("refused");
    expect(verify(r.statement.sql, parser.parse(r.statement.sql)[0]!, input, parser)).toMatch(/read without a fence/);
  });
});

describe("personal data", () => {
  it("returns names and emails as tokens, made inside the fence", () => {
    const r = ok("SELECT email FROM payers");
    expect(r.sql).toMatch(/'tok_' \|\| .*sha256.*AS email/i);
    expect(r.statement.params).toContain(KEY);
  });
  it("turns a looked-up email into its token, so the address is not in the SQL that runs", () => {
    const r = ok("SELECT id FROM payers WHERE lower(email) = 'Ana.Ruiz@example.com'");
    // sha256("k" * 64 + "ana.ruiz@example.com"), worked out with sha256sum
    expect(r.sql).toContain("email = 'tok_e714f7fccbb3'");
    expect(r.sql.toLowerCase()).not.toContain("ana.ruiz");
  });
  it.each([
    ["pattern search", "SELECT id FROM payers WHERE email LIKE '%@example.com'"],
    ["ranges", "SELECT id FROM payers WHERE email > 'm'"],
    ["cutting", "SELECT substring(email, 1, 3) FROM payers"],
    ["joining text", "SELECT email || 'x' FROM payers"],
    ["an alias", "SELECT e FROM (SELECT email AS e FROM payers) x WHERE e LIKE 'a%'"],
    ["casting", "SELECT email::int FROM payers"],
  ])("refuses %s on a token instead of quietly returning nothing", (_n, sql) => {
    expect(refused(sql)).toEqual(["token_misuse"]);
  });
  it("still counts, groups, sorts and joins on tokens", () => {
    ok("SELECT count(DISTINCT email), max(full_name) FROM payers GROUP BY email ORDER BY email");
    ok("SELECT a.id FROM payers a JOIN payers b ON a.email = b.email AND a.id <> b.id");
  });
  it("cleans free text", () => {
    expect(ok("SELECT memo FROM payments").sql).toContain("regexp_replace");
  });
  it("refuses hidden columns by name and leaves them out of *", () => {
    expect(refused("SELECT phone FROM payers")).toEqual(["column_hidden"]);
    const r = ok("SELECT * FROM payouts");
    expect(r.sql).not.toContain("bank_account");
    expect(r.sql).not.toContain("account_holder");
  });
});

describe("a column nobody classified", () => {
  const sql = "SELECT account_holder FROM payouts WHERE status = 'on_hold'";
  it("is refused, and works once it has a class", () => {
    expect(refused(sql)).toEqual(["column_unclassified"]);
    const policy = structuredClone(defaultPolicy);
    policy.tables.payouts!.columns.account_holder = "token";
    expect(ok(sql, policy).sql).toContain("AS account_holder");
  });
});

describe("a bad policy closes the table", () => {
  const change = (f: (p: Policy) => void) => {
    const p = structuredClone(defaultPolicy);
    f(p);
    return p;
  };
  it("customer data marked as shared", () => {
    const p = change((x) => (x.tables.ach_returns!.scope = { kind: "shared" }));
    expect(refused("SELECT * FROM ach_returns", p)).toEqual(["policy_blocked"]);
    ok("SELECT id FROM payouts", p);
  });
  it("a parent that is closed closes its children", () => {
    const p = change((x) => (x.tables.payments!.scope = { kind: "shared" }));
    expect(refused("SELECT * FROM ach_returns", p)).toEqual(["policy_blocked"]);
  });
  it("a merchant key left unused", () => {
    const p = change((x) => (x.tables.payouts!.scope = { kind: "own", platform: "platform_id", merchant: null }));
    expect(refused("SELECT id FROM payouts", p)).toEqual(["policy_blocked"]);
  });
  it("the wrong key", () => {
    const p = change((x) => (x.tables.payouts!.scope = { kind: "own", platform: "merchant_id", merchant: "merchant_id" }));
    expect(refused("SELECT id FROM payouts", p)).toEqual(["policy_blocked"]);
  });
  it("a column the database role may not read", () => {
    const p = change((x) => (x.tables.payouts!.columns.bank_account = "token"));
    expect(refused("SELECT id FROM payouts", p)).toEqual(["policy_blocked"]);
  });
});

describe("anything not on the list is refused", () => {
  it.each([
    ["two statements", "SELECT 1; DROP TABLE ledger.payouts", "not_one_select"],
    ["nothing", "  -- hello", "not_one_select"],
    ["a write", "DELETE FROM payouts", "not_one_select"],
    ["a write inside a CTE", "WITH d AS (DELETE FROM payouts RETURNING *) SELECT * FROM d", "not_allowed"],
    ["SELECT INTO", "SELECT * INTO copy FROM payouts", "not_allowed"],
    ["row locks", "SELECT * FROM payouts FOR UPDATE", "not_allowed"],
    ["SQL hidden in a string", "SELECT query_to_xml('select * from ledger.payouts', true, false, '')", "function"],
    ["changing the caller", "SELECT set_config('app.platform_id', '1', true)", "function"],
    ["reading a file", "SELECT pg_read_file('/etc/passwd')", "function"],
    ["same name in another schema", "SELECT ledger.count(*) FROM payouts", "function"],
    ["a table function", "SELECT * FROM generate_series(1, 100000000)", "not_allowed"],
    ["looking a table up by name", "SELECT 'payouts'::regclass", "type"],
    ["wide padding", "SELECT 'x'::char(10000000)", "type"],
    ["a parameter", "SELECT $1", "not_allowed"],
    ["who am I", "SELECT current_user", "not_allowed"],
    ["recursion", "WITH RECURSIVE r AS (SELECT 1 AS n UNION ALL SELECT n + 1 FROM r) SELECT * FROM r", "recursion"],
    ["a custom operator", "SELECT 1 OPERATOR(ledger.+) 1", "operator"],
    ["slow patterns", "SELECT id FROM payments WHERE status ~ '(a+)+$'", "operator"],
    ["text that doubles", "SELECT 'a' || 'a' || 'a' || 'a' || 'a' || 'a' || 'a'", "growth"],
    ["a very long value", `SELECT '${"x".repeat(400)}'`, "growth"],
    ["hundreds of columns", `SELECT ${Array(61).fill("id").join(", ")} FROM payouts`, "growth"],
    ["text collected over all rows", "SELECT string_agg(memo, '') FROM payments", "function"],
    ["natural joins", "SELECT 1 FROM payouts NATURAL JOIN payments", "not_allowed"],
    ["sampling", "SELECT * FROM payouts TABLESAMPLE system (10)", "not_allowed"],
    ["renaming columns in the alias", "SELECT a FROM payers AS p (a, b, c)", "column_rename"],
  ])("%s", (_name, sql, code) => {
    expect(refused(sql)).toContain(code);
  });
  it("text that is not SQL, or is too long", () => {
    expect(refused("show me the payouts")).toEqual(["syntax"]);
    expect(refused(`SELECT ${"1+".repeat(3000)}1`)).toEqual(["too_long"]);
    expect(refused(`SELECT ${"1+".repeat(1900)}1`)).toEqual(["recheck"]);
  });
});
