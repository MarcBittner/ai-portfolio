import { expect, test } from "vitest";
import { counts, money, retries, type Run } from "./view";

const run: Run = {
  id: 1, pipeline: "p", at: "", status: "succeeded", applied: 6, unchanged: 1, held: 1, rejected: 1,
  steps: [
    { name: "extract", attempts: [{ number: 1, ok: false, message: "", waitedMs: 0 }, { number: 2, ok: true, message: "", waitedMs: 200 }] },
    { name: "load", attempts: [{ number: 1, ok: true, message: "", waitedMs: 0 }] },
  ],
};

test("summarises a run", () => {
  expect(retries(run)).toBe(1);
  expect(counts(run)).toBe("6 written, 1 unchanged, 1 held, 1 rejected");
  expect(money(31)).toBe("$31.00");
});
