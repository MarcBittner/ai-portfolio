import { expect, test } from "vitest";
import type { Report, Work } from "./types";
import { eventText, restore, verdict } from "./view";

const work: Work = { files: [], rule: "x", decisions: {}, receipts: [] };
const answer = (a: string) => ({ answer: a, product: "p", complaints: 0 });
const run = (id: string, wrong: number) => ({
  id, name: id, about: "", wrong, answers_wrong: [],
  records: wrong ? [{ feed: "f", record_id: "C-1", problem: "Deleted record is back", have: "a", should: "gone" }] : [],
});
const report = (over: Partial<Report>): Report => ({
  can_load: false, rule_error: "", runs: [run("once", 0)], runs_failing: 0, findings: [], open: 0, files: [], batches: [], receipt: null, ...over,
});

test("a batch that would be told wrongly is the example", () => {
  const v = verdict(report({ runs: [run("once", 1)], runs_failing: 1, open: 2, batches: [
    { batch_id: "B1", product: "p", before: null, after: answer("passed"), should: answer("failed"), gaps: [], events_before: [], events_after: [] }] }), work);
  expect(v.title).toBe("Do not load yet");
  expect(v.example).toEqual(["Batch B1 would read", "passed", "but the newest records say", "failed"]);
  expect(v.next).toBe("rule");
});

test("a rule that fails only in a rare run is still a stop, with the record", () => {
  const v = verdict(report({ runs: [run("once", 0), run("backfill", 2)], runs_failing: 1 }), work);
  expect(v.example[0]).toContain("C-1");
  expect(v.next).toBe("rule");
});

test("open questions come after the rule, then the load", () => {
  expect(verdict(report({ open: 1 }), work).next).toBe("questions");
  expect(verdict(report({ can_load: true }), work).next).toBe("load");
});

test("damaged stored work is ignored", () => {
  for (const bad of [null, "", "{", "{}", '{"files":[1],"rule":"","decisions":{},"receipts":[]}']) expect(restore(bad)).toBeNull();
  expect(restore(JSON.stringify(work))).toEqual(work);
});

test("an order is shown as last changed, because its date is not the day it was placed", () => {
  const e = { record_id: "PO-1", version: 2, feed: "f", kind: "order", at: "2026-06-09", label: "Gel", amount: 1000, limit: null, unit: "released", over: false, source: "s" };
  expect(eventText(e)).toBe("Order as last changed: 1,000 units of Gel, released");
});
