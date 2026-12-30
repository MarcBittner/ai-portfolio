import { expect, test } from "vitest";
import { lanes, type Booking } from "./view";

test("overlapping stays take separate lines and are marked", () => {
  const stay = (ref: string, arrive: number, depart: number) => ({ ref, arrive, depart }) as Booking;
  const rows = lanes([stay("a", 3, 6), stay("b", 5, 7), stay("c", 7, 9)]);
  expect(rows.map((r) => r.lane)).toEqual([0, 1, 0]);
  expect(rows.map((r) => r.clash)).toEqual([true, true, false]);
});
