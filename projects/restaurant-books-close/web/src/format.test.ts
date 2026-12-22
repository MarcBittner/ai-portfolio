import { expect, test } from "vitest";
import { describe, money } from "./format";

test("money keeps cents and sign", () => {
  expect(money(-123456)).toBe("-$1,234.56");
});

test("a replay reads as nothing new", () => {
  expect(describe({ received: 40, posted: 0, alreadySeen: 40, changed: 0, held: 0 })).toContain("0 new ledger entries, 40 already seen");
});
