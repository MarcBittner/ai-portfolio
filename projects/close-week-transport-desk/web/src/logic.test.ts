import { expect, test } from "vitest";
import { changes, costText, day, harm } from "./logic";
import type { Desk, Review, Row, Transport } from "./types";

const calendar = { first: "2026-09-28", second: "2026-09-29", freeze: "2026-09-30", reopen: "2026-10-08", nights: 1 };
const desk = { calendar, queue: [{ id: "A", title: "Payment file" }, { id: "B", title: "Allocation" }] } as unknown as Desk;
const review = (cost: number, a: number, b: number) =>
  ({ cost, transports: [{ id: "A", window: a, why: "Because." }, { id: "B", window: b, why: "" }] }) as unknown as Review;

test("dates do not move with the reader's time zone", () => expect(day("2026-09-28")).toBe("Mon 28 Sep"));

test("a change says what moved, where to, why, and what it is worth", () => {
  expect(changes(review(64000, 3, 2), review(2400, 2, 2), desk)).toEqual([
    "Payment file moves from after the close to Tue 29 Sep. Because.",
    "Cost of waiting: $64,000 → $2,400.",
  ]);
  expect(changes(review(5, 1, 1), review(5, 1, 1), desk)).toEqual([]);
});

test("each harm names the object and the other transport", () => {
  for (const kind of ["carried", "undone", "missing", "untested pair"] as const) {
    const text = harm({ kind, object: "ZFI_X", change: "K9", by: "K1" }, () => "Old fix");
    expect(text).toContain("ZFI_X");
    expect(text).toContain("K9");
  }
});

test("the cost of waiting shows how it adds up", () => {
  const t = { miss_cost: 40000, day_cost: 2400 } as Transport;
  expect(costText(t, { window: 3, cost: 64000 } as Row, calendar)).toBe("$64,000: $40,000 for missing the close and $2,400 a day for 10 days");
  expect(costText(t, { window: 2, cost: 2400 } as Row, calendar)).toBe("$2,400 a day for 1 day");
});
