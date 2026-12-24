import { expect, test } from "vitest";
import type { Finding, Settings } from "./types";
import { adjust, hours, keptFlags, mark, undecided } from "./view";

const f = (criterion: string): Finding => ({ criterion, quote: "", why: "", by: "rule" });

test("quotes are marked and the text stays complete", () => {
  const text = "Gap: many (all) fail.\nO1. Understand\n  the risk";
  const parts = mark(text, ["O1. Understand the risk", "many (all) fail."]);
  expect(parts.filter((p) => p.hit >= 0).map((p) => p.hit)).toEqual([1, 0]);
  expect(parts.map((p) => p.text).join("")).toBe(text);
});

test("overlapping, missing and empty quotes do no harm", () => {
  const parts = mark("one two three", ["one two", "two three", "four", " "]);
  expect(parts).toEqual([{ text: "one two", hit: 0 }, { text: " three", hit: -1 }]);
});

test("only kept findings and own ticks are recorded, once each", () => {
  const findings = [f("tested"), f("level"), f("tested")];
  expect(undecided(findings, { 0: true })).toBe(2);
  expect(keptFlags(findings, { 0: true, 1: false, 2: true }, ["gap"])).toEqual(["gap", "tested"]);
});

test("coaching never exceeds the week", () => {
  const s: Settings = { hours: 12, coaching_hours: 4, peer_hours: 1, catch_bar: 0.8, critical: [] };
  expect(adjust(s, { hours: 3 }).coaching_hours).toBe(3);
  expect(adjust(s, { hours: 20 }).coaching_hours).toBe(4);
});

test("minutes read as hours", () => expect(hours(135)).toBe("2.25 h"));
