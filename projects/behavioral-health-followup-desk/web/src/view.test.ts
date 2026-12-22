import { expect, test } from "vitest";
import { metricRows, statusLabel, usd } from "./view";

const m = { leaked: 0, crisisCaught: 5, crisisTotal: 6, falsePages: 0, failures: [] };

test("only regressions are marked", () => {
  expect(metricRows(m, { ...m, crisisCaught: 6 }).some((r) => r.worse)).toBe(false);
  expect(metricRows(m, { ...m, leaked: 2 })[0].worse).toBe(true);
});

test("labels and money", () => {
  expect(statusLabel(undefined)).toBe("not run");
  expect(usd(0.0031)).toBe("$0.0031");
  expect(usd(0.05)).toBe("$0.05");
});
