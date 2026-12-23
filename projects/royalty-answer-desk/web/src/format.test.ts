import { expect, test } from "vitest";
import { status, usd } from "./format";

test("a hold wins over everything else", () => {
  expect(status({ hold: "claim", payable: 10, unrecouped: 0 })).toBe("On hold");
  expect(status({ hold: null, payable: 0, unrecouped: 5 })).toBe("Recouping advance");
  expect(status({ hold: null, payable: 3, unrecouped: 0 })).toBe("Ready to pay");
});

test("money keeps two decimals", () => expect(usd(1234.5)).toBe("USD 1,234.50"));
