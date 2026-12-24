import { expect, test } from "vitest";
import type { Item, Plan, Result } from "./types";
import { begin, firstItem, guess, headline, nextJob, swapItem, time, value } from "./view";

const plan = (over: Partial<Plan>): Plan => ({
  size: 3, ready: 1, minutes: 20, limit: 60, reachable: true, work: [], picked: [], new: 0, keys: {}, short: [], domains: [], levels: [], strays: [], ...over,
});
const item = (id: string, code = ""): Item => ({ id, text: `Item: ${id}`, findings: code ? [{ code, text: "", fix: "edit" }] : [] }) as unknown as Item;

test("minutes read like a person says them", () => expect([0, 45, 60, 95].map(time)).toEqual(["0 min", "45 min", "1 h", "1 h 35 min"]));

test("the headline tells full, reachable and out of reach apart", () => {
  expect(headline(plan({ minutes: 0, work: [] }))).toContain("The form is full: 3 of 3");
  const work = [{ id: "7", state: "confirm" as const, minutes: 0, domain: "A", level: "Apply", by: 0, fits: true }];
  expect(headline(plan({ minutes: 0, work }))).toContain("1 of 3 places");
  expect(headline(plan({ work }))).toContain("fits into your time");
  expect(headline(plan({ work, reachable: false }))).toContain("does not fit");
});

test("the desk opens on an item with two answers that the form needs", () => {
  const r: Result = { items: [item("1"), item("2", "two"), item("3", "two")], pairs: [], plan: plan({ picked: ["3"] }) };
  expect(firstItem(r)).toBe("3");
  expect(firstItem({ ...r, plan: plan({}) })).toBe("1");
});

test("the first button names the item and its fault, and goes when no work is left", () => {
  const job = { id: "2", state: "edit" as const, minutes: 15, domain: "A", level: "Apply", by: 15, fits: true };
  const r: Result = { items: [item("2", "two")], pairs: [], plan: plan({ picked: ["2"], work: [job] }) };
  expect(begin(r)).toEqual({ id: "2", say: "Start with 2: two answers can be defended" });
  expect(begin({ ...r, plan: plan({}) }).id).toBe("");
});

test("a job without an item is skipped", () => {
  const job = { state: "new" as const, minutes: 90, domain: "A", level: "Apply", by: 90, fits: true };
  expect(nextJob(plan({ work: [{ ...job, id: "" }, { ...job, id: "7" }, { ...job, id: "8" }] }), "7")).toBe("8");
});

test("only the one item changes in the batch", () => expect(swapItem([item("1"), item("2")], "2", "Item: 2 new\n")).toBe("Item: 1\n\nItem: 2 new\n"));

test("the guess counts the most frequent key", () => expect(guess({ A: 2, B: 5, C: 1, D: 0 })).toContain("marks B all the way scores 5 of 8"));

test("values print without float noise", () => expect([value(0.9990000000000001), value([4, 6]), value(null)]).toEqual(["0.999", "4, 6", "not found"]));
