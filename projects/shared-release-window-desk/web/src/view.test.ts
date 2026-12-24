import { expect, test } from "vitest";
import type { Space } from "./types";
import { at, excerpt, moved, newChange, verdict } from "./view";

const space: Space = {
  window: { start: "22:00", minutes: 240, engineers: 2, keep_way_back: true },
  clusters: [{ name: "k", cloud: "Azure", version: "1.31", live: "a:\n  b: 1\n  c: 2\n  d: 3" }],
  changes: [],
};

test("clock passes midnight", () => {
  expect(at("22:00", 135)).toBe("00:15");
  expect(at("22:00", 1440)).toBe("22:00");
});

test("excerpt marks the line and drops shared indent", () => {
  const evidence = { source: "live:k", file: "", line: 3, text: "" };
  expect(excerpt(space, evidence, 1)).toEqual([
    { number: 2, text: "b: 1", hit: false }, { number: 3, text: "c: 2", hit: true }, { number: 4, text: "d: 3", hit: false }]);
  expect(excerpt(space, { ...evidence, source: "CHG-9" })).toEqual([]);
  expect(excerpt(space, { ...evidence, line: 0 })).toEqual([]);
});

test("moving past either end changes nothing", () => {
  expect(moved([1, 2, 3], 0, 1)).toEqual([2, 1, 3]);
  expect(moved([1, 2, 3], 0, -1)).toEqual([1, 2, 3]);
  expect(moved([1, 2, 3], 2, 1)).toEqual([1, 2, 3]);
});

test("new changes get a free id and the verdict counts", () => {
  const one = newChange(space);
  const two = { ...space, changes: [one] };
  expect(newChange(two).id).toBe("NEW-2");
  expect(verdict(two, 1)).toBe("1 change. Run in this order, 1 step goes wrong.");
  expect(verdict({ ...space, changes: [{ ...one, pipeline: "Jenkins" }] }, 0)).toBe("1 green pipeline. In this order nothing goes wrong.");
  expect(verdict(space, 0)).toBe("The queue is empty.");
});
