import { expect, test } from "vitest";
import { Desk } from "../src/server/engine";

const WS = "44444444-4444-4444-8444-444444444444";

test("the numbers in the README's guided path", () => {
  const desk = new Desk(":memory:");
  desk.open(WS);
  desk.decide(WS, { units: 2000, charge: "now", phone: "no" });
  desk.goLive(WS);
  desk.setDown(WS, "crm", true);
  desk.traffic(WS);
  let s = desk.state(WS);
  expect([s.idea.sold, s.systems.crm.count, s.systems.crm.waiting]).toEqual([56, 0, 56]);
  desk.setDown(WS, "crm", false);
  expect(desk.state(WS).systems.crm).toMatchObject({ count: 56, waiting: 0 });
  desk.drop(WS, "");
  s = desk.state(WS);
  expect(s.receipt).toMatchObject({ refunded: 55, byHand: 0, personalLeft: 1 });
  const owed = s.orders.find((o) => o.state === "refund failed")!;
  desk.settle(WS, owed.id, "Transfer 7741");
  s = desk.state(WS);
  expect(s.idea.state).toBe("closed");
  // 60 people, 2 of every 5 asked to stay; none of those had a declined card at the 8th, 23rd, 38th or 53rd place.
  expect(s.receipt).toMatchObject({ refunded: 55, byHand: 1, told: 56, stayed: 24, erased: 56, personalLeft: 0 });
});
