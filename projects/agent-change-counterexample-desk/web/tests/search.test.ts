import { describe, expect, test } from "vitest";
import { check, checkCases, whatMatters } from "../lib/search";
import { plantedVersions } from "../lib/planted";
import { ownCases } from "../lib/csv";
import { keptTest } from "../lib/keep";
import { tallyTests } from "../lib/situations";
import type { Case, Engine, Settings } from "../lib/types";
import { native, sample } from "./native";

const agreed: Settings = { rounding: "line", maxStatements: 4 };
const run = (code: string, settings = agreed, seed = 7) => check(native, code, settings, { seed, cases: 300 });

test.concurrent("attempt 1: the smallest case is two orders in one second, one order a page", async () => {
  const result = await run(sample(1));
  expect(result.findings.map((f) => f.rule)).toEqual(["once"]);
  const { smallest } = result.findings[0]!;
  expect(smallest.pageSize).toBe(1);
  expect(smallest.late).toBeNull();
  expect(smallest.orders.map((o) => [o.id, o.company])).toEqual([[1, 1], [2, 1]]);
  expect(smallest.orders[0]!.placedAt).toBe(smallest.orders[1]!.placedAt);
});

test.concurrent("attempt 1: one second between the orders, or a longer page, makes it pass", async () => {
  const { smallest } = (await run(sample(1))).findings[0]!;
  const tries = await whatMatters(native, sample(1), smallest, "once", agreed);
  expect(tries).toEqual([
    { change: "Put one second between order 2 and order 1", passes: true },
    { change: "Show 2 orders a page", passes: true },
  ]);
});

test.concurrent("attempt 2: three orders in one second, the middle one another company's", async () => {
  const result = await run(sample(2));
  expect(result.findings.map((f) => f.rule)).toEqual(["own"]);
  expect(result.findings[0]!.smallest.orders.map((o) => o.company)).toEqual([1, 2, 1]);
});

test.concurrent("attempt 3 passes, for several seeds", async () => {
  const results = await Promise.all([1, 2, 3, 4].map((seed) => run(sample(3), agreed, seed)));
  expect(results.map((r) => r.findings)).toEqual([[], [], [], []]);
});

test.concurrent("the client changes the rounding rule: the same code is now wrong, on one order", async () => {
  const result = await run(sample(3), { ...agreed, rounding: "order" });
  expect(result.findings.map((f) => f.rule)).toEqual(["money"]);
  expect(result.findings[0]!.smallest.orders).toHaveLength(1);
});

test.concurrent("the same seed gives the same case", async () => {
  expect((await run(sample(2))).findings).toEqual((await run(sample(2))).findings);
});

describe("the checker's own exam", () => {
  test.concurrent.each(plantedVersions(sample(3)).map((p) => [p.name, p] as const))("%s", async (_name, planted) => {
    const rules = (await run(planted.code)).findings.map((f) => f.rule);
    if (planted.breaks === null) expect(rules).toEqual([]);
    else expect(rules).toContain(planted.breaks);
  });
});

test.concurrent("every kept case is a test that fails on the code it came from and passes on attempt 3", async () => {
  const wrong = [sample(1), sample(2), ...plantedVersions(sample(3)).filter((p) => p.breaks).map((p) => p.code)];
  await Promise.all(wrong.map(async (code) => {
    for (const finding of (await run(code)).findings) {
      const file = `<?php\n${keptTest(finding, agreed)}`;
      expect((await native.runTests(code, file)).tests, file).toMatchObject([{ pass: false }]);
      expect((await native.runTests(sample(3), file)).tests, file).toMatchObject([{ pass: true, message: null }]);
    }
  }));
});

test.concurrent("reads the reader's own orders and tries every page size", () => {
  const { cases, names, errors } = ownCases([
    "order,company,placed at,quantity,unit price,discount %,invoice",
    "11,Fernway,2026-10-01 08:00:00,2,12.50,7.5,A-1",
    "12,Fernway,2026-10-01 08:00:00,1,3,0,",
    "12,Fernway,2026-10-01 08:00:00,4,0.99,0,",
    "13,Osprey,2026-10-02 08:00:00,1,1.00,0,",
  ].join("\n"), "Fernway");
  expect(errors).toEqual([]);
  expect(Object.values(names)).toEqual(["Fernway", "Osprey"]);
  expect(cases.map((c) => c.pageSize)).toEqual([1, 2, 3]);
  expect(cases[0]!.orders[0]).toEqual({ id: 11, company: 1, placedAt: "2026-10-01 08:00:00", discountBp: 750, invoice: "A-1", lines: [{ quantity: 2, unitCents: 1250 }] });
  expect(cases[0]!.orders[1]!.lines).toHaveLength(2);
});

test.concurrent("says which line of the pasted orders is wrong, and why", () => {
  const { cases, errors } = ownCases([
    "x,Fernway,2026-10-01 08:00:00,2,12.50,7.5,A-1",
    "12,Fernway,2026-02-30 08:00:00,1,3,0,",
    "13,Fernway,2026-10-01 08:00:00,1,3.005,0,",
    "14,Fernway,2026-10-01 08:00:00,1,3,101,",
    "15,Fernway,2026-10-01 08:00:00,1",
  ].join("\n"), "Fernway");
  expect(cases).toEqual([]);
  expect(errors.map((e) => e.split(":")[0])).toEqual(["Line 1", "Line 2", "Line 3", "Line 4", "Line 5"]);
  expect(ownCases("", "Fernway").errors).toHaveLength(1);
  expect(ownCases("1,Osprey,2026-10-01 08:00:00,1,3,0,", "Fernway").errors[0]).toContain("Fernway");
});

test.concurrent("broken PHP, a missing class and exit() stop the check with a reason", async () => {
  await expect(run("<?php\nclass {")).rejects.toMatchObject({ stopped: { line: 2, file: "OrderHistory.php" } });
  await expect(run("<?php class Other {}")).rejects.toThrow("must declare the class OrderHistory");
  await expect(run("<?php exit;")).rejects.toThrow("ended the PHP process");
});

test.concurrent("200 own orders reach PHP in small jobs, so that a slow phone finishes each in time", async () => {
  const rows = Array.from({ length: 200 }, (_, i) => `${i + 1},Fernway,2026-10-01 08:00:0${i % 10},1,10,0,`);
  const { cases, errors } = ownCases(rows.join("\n"), "Fernway");
  expect(errors).toEqual([]);
  let largest = 0;
  const counting: Engine = {
    ...native,
    runCases: (code: string, job: Case[]) => {
      if (job.length > 1) largest = Math.max(largest, job.reduce((n, c) => n + c.orders.length, 0));
      return native.runCases(code, job);
    },
  };
  const { findings } = await checkCases(counting, sample(1), agreed, cases, { keepValues: true });
  expect(findings[0]!.smallest.orders).toHaveLength(2);
  expect(largest).toBeLessThanOrEqual(400);
});

test.concurrent("reads a quoted company name with a comma in it, as a spreadsheet writes it", () => {
  const { names, cases, errors } = ownCases('1,"Fernway, ""North""",2026-10-01 08:00:00,1,9.99,0,A-1', 'Fernway, "North"');
  expect(errors).toEqual([]);
  expect(names).toEqual({ 1: 'Fernway, "North"' });
  expect(cases[0]!.orders[0]!.invoice).toBe("A-1");
});

test.concurrent("a row that starts with an empty value names the missing order number", () => {
  expect(ownCases(",Fernway,2026-10-01 08:00:00,1,9.99,0,", "Fernway").errors).toEqual(['Line 1: "" is not an order number']);
});

test.concurrent("a total the API cannot carry is a fault of the line, not of the change", () => {
  const { errors } = ownCases("1,Fernway,2026-10-01 08:00:00,100000,999999.99,0,", "Fernway");
  expect(errors).toEqual(["Order 1 comes to more than 21,474,836.47 before the discount, the most a GraphQL Int can carry in cents."]);
});

test.concurrent("the agent's tests count each order list once, and lists that were only opened by number count too", async () => {
  const two = tallyTests((await native.runTests(sample(2), sample(2, "OrderHistoryTest"))).tried);
  expect(two).toMatchObject({ tie: 1, "foreign-tie": 0, "no-invoice": 1, "part-cent": 0 });
  const opened = `<?php it('opens', function () {
    same(null, buyer(1, [order(1, 1, '2026-11-02 09:00:00', [[1, 15]], discountBp: 1000, invoice: null)])->open(1)['invoiceNumber']);
  });`;
  expect(tallyTests((await native.runTests(sample(3), opened)).tried)).toMatchObject({ "no-invoice": 1, "part-cent": 1, full: 0, "long-page": 0 });
});
