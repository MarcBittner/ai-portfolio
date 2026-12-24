import { expect, it } from "vitest";
import { advise, decide, measure, type Rule } from "./rule";
import { makeAudit, NEW, SKUS } from "./sample";
import { spec } from "./spec";

const team = { limit: 1, perDay: 300, minutes: 3, hours: 6 };
const write = (rule: Rule) => {
  const m = measure(makeAudit(), SKUS, rule);
  return spec(rule, team, m, advise(m, team), NEW, SKUS);
};

it("holds the chosen checks and no other, numbered in order", () => {
  const text = write({ on: ["weight", "variant"], missing: "person" });
  expect(text).toMatch(/2\. Check weight.*\n3\. Check variant.*\n4\. All checks agree/);
  expect(text).not.toMatch(/Check count|Check price/);
});

it("has a case for each listing with the result the rule really gives", () => {
  const rule: Rule = { on: ["weight", "count", "variant"], missing: "person" }, text = write(rule);
  for (const l of NEW) {
    const line = text.split("\n").find((x) => x.startsWith(`| ${l.title} |`))!;
    expect(line.includes("| link ")).toBe(decide(l, SKUS, rule).alone);
  }
  expect(text).toContain("| person: weight, pack count in the title |");
  expect(text).toContain("Switch the rule off at 6 or more wrong.");
  expect(text).toContain("Verdict: Switch this rule on.");
});

it("does not read like an order to ship when the rule fails", () => {
  expect(write({ on: [], missing: "person" })).toContain("Verdict: Keep this rule switched off.");
});

it("holds the catalog, so that the cases can be run without a question", () => {
  const text = write({ on: ["weight", "count"], missing: "person" });
  for (const s of SKUS) expect(text).toContain(`| ${s.id} | ${s.name} | ${s.barcode} |`);
  expect(text).toContain("30 Count");
  expect(text).not.toMatch(/opened/);
});
