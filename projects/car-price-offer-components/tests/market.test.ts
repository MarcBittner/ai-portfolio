import { histogram, market, publish, rate } from "../src/server/market";

const sales = Array.from({ length: 100 }, (_, i) => 20000 + i * 100);

test("rates a price by the share of local sales below it", () => {
  expect(rate(20000, sales)).toBe("GREAT");
  expect(rate(25000, sales)).toBe("FAIR");
  expect(rate(29000, sales)).toBe("ABOVE");
});

test("histogram counts every sale once", () => {
  expect(histogram(sales).reduce((n, b) => n + b.count, 0)).toBe(100);
});

test("a buying program takes its saving off each offer", () => {
  const open = market("v1", "cove-sedan", "coast", "public").offers[0];
  const member = market("v1", "cove-sedan", "coast", "warehouse").offers[0];
  expect(member.memberPrice).toBe(open.price - 750);
});

test("a published offer is seen only by the visitor who published it", () => {
  publish("a", "cove-sedan", "coast", "junction", 26000);
  const mine = market("a", "cove-sedan", "coast", "public").offers.find((o) => o.id === "junction");
  const theirs = market("b", "cove-sedan", "coast", "public").offers.find((o) => o.id === "junction");
  expect(mine).toMatchObject({ price: 26000, published: true });
  expect(theirs?.published).toBe(false);
});

test("refuses an offer outside the allowed range and unknown ids", () => {
  expect(() => publish("a", "cove-sedan", "coast", "junction", 100)).toThrow(/between/);
  expect(() => market("a", "nope", "coast", "public")).toThrow("Unknown vehicle");
});
