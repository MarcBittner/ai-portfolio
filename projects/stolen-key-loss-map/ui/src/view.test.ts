import { expect, test } from "vitest";
import type { Report } from "./types";
import { bytes, clock, comparison, depth, full, outcomeOf, short } from "./view";

test("losses are written in words and numbers", () => {
  expect([0, 30_000, 495_000, 1_485_000, 2_000_000, "no limit" as const].map(short)).toEqual(["0", "30k", "495k", "1.49M", "2M", "no limit"]);
  expect(full(1_485_000)).toBe("1,485,000");
  expect(full("no limit")).toBe("no limit");
});

test("a larger loss never has a lighter tint", () => {
  const steps = [0, 1, 99_999, 100_000, 2_000_000, 9_000_000, "no limit" as const].map(depth);
  expect(steps).toEqual([...steps].sort());
});

test("a pair is found in either order", () => {
  const pair = { a: "mint", b: "allowlist", loss: 5 };
  const report = { rows: [{ id: "mint", loss: 0 }], pairs: [pair] } as unknown as Report;
  expect(outcomeOf(report, ["allowlist", "mint"])?.loss).toBe(5);
  expect(outcomeOf(report, ["mint"])?.loss).toBe(0);
});

test("computed and measured are compared only at the end, and may differ", () => {
  expect(comparison(5, 5, false).state).toBe("wait");
  expect(comparison(5, 5, true).state).toBe("equal");
  expect(comparison(5, 4, true).state).toBe("differ");
});

test("the size is counted in bytes, as on the server", () => {
  expect(bytes("é")).toBe(2);
  expect(clock(1455)).toBe("24:15");
});
