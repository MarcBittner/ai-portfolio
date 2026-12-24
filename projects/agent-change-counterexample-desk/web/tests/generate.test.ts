import { afterEach, expect, test, vi } from "vitest";
import { generate } from "../lib/generate";

afterEach(() => vi.restoreAllMocks());

/** Browsers may sort in different ways, and one browser changes its way once the code is hot. */
test("the same seed gives the same order lists, however the browser sorts", () => {
  const usual = generate(7, 300);
  vi.spyOn(Array.prototype, "sort").mockImplementation(function (this: unknown[], compare: (a: unknown, b: unknown) => number = () => 0) {
    for (let i = 0; i < this.length; i++) {
      for (let k = i + 1; k < this.length; k++) if (compare(this[i], this[k]) > 0) [this[i], this[k]] = [this[k], this[i]];
    }
    return this;
  });
  const other = generate(7, 300);
  vi.restoreAllMocks();
  expect(other).toEqual(usual);
});

test("order numbers are mixed, and each is used once", () => {
  const lists = generate(7, 300).map((c) => c.orders.map((o) => o.id));
  for (const ids of lists) expect([...ids].sort((a, b) => a - b)).toEqual(ids.map((_, i) => i + 1));
  expect(lists.some((ids) => ids[0] !== 1)).toBe(true);
});
