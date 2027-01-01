import { expect, test } from "vitest";
import type { Desk } from "./types";
import { count, filterRows, freeId, nextStep } from "./view";

const rule = { field: "item", value: "gift card", outcome: "manager", hits: 6, of: 6 };
const desk = (more: object) => ({
  from_past: { count: 0 }, odd: { rows: [], rule: null }, versions: [{}], questions: [], changed: false,
  next_week: 0, live: [], rows: [], ...more,
}) as unknown as Desk;

test("the guided path offers one step at a time, in order", () => {
  expect(nextStep(desk({ from_past: { count: 10 }, versions: [] }), false)).toBe("take_past");
  expect(nextStep(desk({ odd: { rows: [], rule }, versions: [] }), false)).toBe("add_rule");
  expect(nextStep(desk({ odd: { rows: [], rule }, versions: [] }), true)).toBe("launch");
  expect(nextStep(desk({ next_week: 14 }), false)).toBe("next_week");
  expect(nextStep(desk({ questions: [{ waiting: ["a"] }] }), false)).toBe("answer");
  expect(nextStep(desk({ changed: true }), false)).toBe("launch");
  expect(nextStep(desk({}), false)).toBe("done");
});

test("an answer that is not live yet does not hide another question that requests wait for", () => {
  expect(nextStep(desk({ changed: true, questions: [{ waiting: ["a"] }] }), false)).toBe("answer");
});

test("the table follows the question", () => {
  const rows = [{ id: "a", possible: ["x", "y"] }, { id: "b", possible: ["x"] }, { id: "c", possible: ["x", "y"] }];
  const d = desk({ rows, questions: [{ id: "c1", past: ["c"] }], odd: { rows: ["b"], rule: null } });
  const ids = (f: Parameters<typeof filterRows>[1]) => filterRows(d, f).map((r) => r.id).join("");
  expect([ids("open"), ids("rule"), ids("differ"), ids("q:c1"), ids("q:gone"), ids("all")]).toEqual(["ac", "b", "b", "c", "", "abc"]);
});

test("small words", () => {
  expect(count(1, "request")).toBe("1 request");
  expect(count(1200, "request")).toBe("1,200 requests");
  expect(freeId(desk({ live: [{ row: { id: "my-1" } }] }))).toBe("MY-2");
  expect(freeId(desk({ rows: [{ id: "MY-1" }] }))).toBe("MY-2");
});
