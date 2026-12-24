import { expect, test } from "vitest";
import type { Finding, Review } from "./types";
import { changeText, days, findingAt, hours, place, usd, verdict, when } from "./view";

test("clock text does not move with the reader's time zone", () => {
  const at = (Date.UTC(2026, 11, 7, 6) - Date.UTC(2000, 0, 1)) / 60000;
  expect(when(at)).toBe("Mon 06:00");
  expect(days(at, at + 7 * 1440).map((d) => d.label)).toEqual(["Mon 7", "Tue 8", "Wed 9", "Thu 10", "Fri 11", "Sat 12", "Sun 13"]);
});

test("money and hours", () => {
  expect(usd(2032080)).toBe("$20,320.80");
  expect(usd(-5)).toBe("-$0.05");
  expect(hours(210)).toBe("3 h 30 min");
});

test("a block is cut at the edge of the week", () => {
  expect(place(-10, 50, 0, 100)).toEqual({ left: "0%", width: "50%" });
});

test("a block on the board opens the finding that explains it", () => {
  const at = (Date.UTC(2026, 11, 11, 14) - Date.UTC(2000, 0, 1)) / 60000;
  const f = (id: string, post: string, reason: string) =>
    ({ id, post, reason, windows: [["2026-12-11 14:00", "2026-12-11 22:00"]] }) as unknown as Finding;
  const all = [f("a", "DOCK", "rate"), f("b", "DOCK", "double_billed"), f("c", "GATE", "not_worked")];
  expect(findingAt(all, "DOCK", [at, at + 480, "open"])?.id).toBe("b");
  expect(findingAt(all, "GATE", [at + 480, at + 500, "open"])).toBeUndefined();
});

test("the verdict and the change are said in words", () => {
  const m = { billed: 100, payable: 100, disputed: 0, held: 0, credit: 0, credit_capped: false, pay_now: 100 };
  expect(verdict({ money: m } as Review)).toContain("in full");
  expect(verdict({ money: { ...m, disputed: 40, pay_now: 60 } } as Review)).toBe("Short-pay this invoice: $0.60 of $1.00 now.");
  expect(changeText({ about: "", pay_now: -52500, disputed: 18200, held: -18200, credit: 52500, fill: [93.94, 93.27], step: ["Written warning", "Cure notice"] }))
    .toBe("Pay now falls by $525.00. Disputed rises by $182.00. The service credit grows by $525.00. Fill rate goes from 93.94% to 93.27%. Vendor step: Written warning becomes Cure notice.");
});
