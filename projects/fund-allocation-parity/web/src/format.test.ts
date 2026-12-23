import { expect, test } from "vitest";
import { money, signed } from "./format";

test("amounts keep cents and differences keep their sign", () => {
  expect(money(1234.5)).toBe("1,234.50");
  expect(signed(-0.01)).toBe("-0.01");
  expect(signed(12)).toBe("+12.00");
});
