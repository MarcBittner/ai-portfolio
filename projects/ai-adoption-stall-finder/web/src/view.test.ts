import { expect, test } from "vitest";
import type { Link, Review, Step } from "./api";
import { cell, change, first, fromHash, headline, readNumber, TABS, toHash } from "./view";

const link = (key: string, status: Link["status"]): Link => ({ key, label: key, status, evidence: "" });
const step = (l: string) => ({ link: l }) as Step;

test("only the first broken link says fix first", () => {
  const g = { first_break: "allowed", steps: [step("allowed"), step("skill")] };
  expect(cell(link("allowed", "broken"), g).text).toBe("Fix first");
  expect(cell(link("skill", "broken"), g).text).toBe("Then");
});

test("a broken link in a group that is growing asks for nothing", () => {
  expect(cell(link("backing", "broken"), { first_break: null, steps: [] }).text).toBe("Weak");
});

test("the headline follows the numbers down to zero", () => {
  const h = { groups: 10, action: 7, training: 1, booked: 4, hold: 3, booked_hours: 52, booked_days: 8, hold_hours: 36,
    hold_days: 6 } as Review["headline"];
  expect(headline(h).title).toBe("AI use needs a fix in 7 of 10 groups. Training is the right first step in 1.");
  expect(headline(h).sub).toContain("Hold 3 and get back 36 hours and 6 travel days");
  expect(headline({ ...h, action: 0, booked: 0 })).toEqual({ title: "No fix is open in the 10 groups shown.", sub: "No workshops are booked." });
});

test("a half-typed or impossible number is not sent", () => {
  expect(readNumber("", 0, 500, true)).toBeNull();
  expect(readNumber("501", 0, 500, true)).toBeNull();
  expect(readNumber("2.5", 0, 500, true)).toBeNull();
  expect(readNumber("2.5", 0, 500, false)).toBe(2.5);
});

test("change is said in people", () => {
  expect(change({ habit: 7, habit_before: 12 })).toBe("−5 in four weeks");
  expect(change({ habit: 7, habit_before: null })).toBe("");
});

test("each screen has its own address, and an unknown one opens the review", () => {
  expect(TABS.map((t) => fromHash(toHash(t)))).toEqual([...TABS]);
  expect(fromHash("#nowhere")).toBe("Monday review");
});

test("the narrow screen names the first link to fix", () => {
  expect(first({ first_break: "job", steps: [], links: [{ ...link("job", "broken"), label: "Real task" }] })).toBe("Fix first: real task");
  expect(first({ first_break: null, steps: [], links: [] })).toBe("");
});
