import { expect, test } from "vitest";
import type { Desk } from "./types";
import { EMPTY, day, marked, moment, nextStep, place, restore, span } from "./view";

test("time left reads like a clock", () => {
  expect([span(380), span(45), span(2500)]).toEqual(["6 h 20 min", "45 min", "1 d 17 h"]);
  expect(moment("2026-10-05T15:20")).toBe("Mon 5 Oct, 15:20");
  expect(day("2026-09-14")).toBe("Mon 14 Sep");
});

test("quotes are marked where they stand and a missing quote marks nothing", () => {
  const text = "How is it stored? One tablet was cracked. Thanks.";
  expect(marked(text, ["One tablet was cracked."]).map((p) => [p.text, p.hit])).toEqual([
    ["How is it stored? ", false], ["One tablet was cracked.", true], [" Thanks.", false]]);
  expect(marked(text, ["not there", ""])).toEqual([{ text, hit: false }]);
  expect(marked("", [])).toEqual([]);
});

test("damaged storage is a fresh start, not a crash", () => {
  for (const bad of [null, "", "{", "7", "null", '{"handed_over":"x","fix":[1]}']) expect(restore(bad)).toEqual(EMPTY);
  expect(restore('{"handed_over":["MI-1"]}').handed_over).toEqual(["MI-1"]);
});

test("the next step follows the decisions", () => {
  const c = { id: "A", clock: {}, cause: "x" };
  const desk = { queue: ["A"], conversations: [c], deviations: [{ key: "k", affected: ["A"] }] } as unknown as Desk;
  const step = (d: object) => nextStep(desk, { ...EMPTY, ...d })?.focus;
  const a = { handed_over: ["A"] }, b = { ...a, looked: ["k"] }, e = { ...b, corrected: ["A"] };
  expect([step({}), step(a), step(b), step(e)]).toEqual(["hand-over", "find-all", "approve", "fix-delete_old"]);
  expect(step({ ...e, tried: { k: ["delete_old"] }, fix: { k: "delete_old" } })).toBe("fix-in_force");
  expect(step({ ...e, tried: { k: ["delete_old", "in_force"] }, fix: { k: "in_force" } })).toBe("close");
  expect(step({ closed: { k: "record" } })).toBeUndefined();
});

test("a day sits in proportion on the time line", () => {
  expect(place("2026-09-14", "2026-09-14", "2026-10-05")).toBe(0);
  expect(place("2026-09-24T12:00", "2026-09-14", "2026-10-05")).toBe(50);
  expect(place("2025-01-01", "2026-09-14", "2026-10-05")).toBe(0);
});
