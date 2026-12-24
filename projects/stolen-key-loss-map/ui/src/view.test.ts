import { expect, test } from "vitest";
import type { Report } from "./types";
import { byLoss, bytes, clock, comparison, costLine, depth, full, outcomeOf, short } from "./view";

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

test("the most expensive key comes first and is named with its amount", () => {
  const rows = [{ title: "mint key", loss: 0 }, { title: "redeem key", loss: 900_000 }, { title: "operations key", loss: 1_485_000 }];
  const report = (r: object[]) => ({ hours: 72, rows: r }) as unknown as Report;
  expect(byLoss(report(rows).rows).map((r) => r.title)).toEqual(["operations key", "redeem key", "mint key"]);
  expect(costLine(report(rows))).toBe("Most expensive alone: the operations key, up to 1,485,000 in 72 hours.");
  expect(costLine(report([...rows, { title: "admin key", loss: "no limit" }]))).toBe("Most expensive alone: the admin key, with no limit to the loss.");
  expect(costLine(report([rows[0]]))).toBe("No key alone brings a thief anything in 72 hours.");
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
