import { expect, test } from "vitest";
import { amountInWords, money, parseMoney } from "./money";
import { headline, timesPaid } from "./words";

test.each([
  [125_000, "One thousand two hundred fifty and 00/100"],
  [4_210, "Forty-two and 10/100"],
  [7, "Zero and 07/100"],
  [100_000_000, "One million and 00/100"],
  [1_901_305, "Nineteen thousand thirteen and 05/100"],
])("%i cents in words", (cents, text) => expect(amountInWords(cents)).toBe(text));

test.each([
  ["1250", 125_000], ["$1,250.00", 125_000], ["0.29", 29], ["1.5", null], ["1,25", null], ["-3", null], ["", null],
  ["0", null], ["1000000.01", null], ["1e3", null],
])("reads %s", (text, cents) => expect(parseMoney(text)).toBe(cents));

test("shows dollars", () => expect(money(125_000)).toBe("$1,250.00"));

const side = (paid_times: number, faults: string[] = []) => ({ paid_times, faults, bank_cents: 0, booked_cents: 0, tape: [] });

test("the headline says only what the run showed", () => {
  const run = { attack: "presses", amount_cents: 125_000, presses: 20, plain: side(14, ["x"]), guarded: side(1) };
  expect(headline(run)).toBe("The usual code paid one check 14 times. This design paid it once.");
  expect(headline({ ...run, plain: side(1) })).toBe("Both paid it once this time. Run it again, races do not always show.");
  expect(headline({ ...run, plain: side(1, ["void"]) })).toBe("The usual code let the money leave after a void. This design let only one of the two happen.");
  expect(headline({ ...run, guarded: side(2, ["x"]) })).toBe("This design failed the attack. Its faults are listed below.");
  expect([1, 2, 5].map(timesPaid)).toEqual(["once", "twice", "5 times"]);
});
