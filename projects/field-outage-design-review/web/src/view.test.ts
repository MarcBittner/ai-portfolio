import { describe, expect, it } from "vitest";
import { compact, holds, nearest, price, sameSet, ticks, withoutFirmware } from "./view";

describe("numbers", () => {
  it("shortens without a jump at the edges", () => {
    expect([0, 999, 1500, 999_949, 999_960, 3_328_000].map(compact)).toEqual(["0", "999", "1.5k", "999.9k", "1M", "3.3M"]);
  });
  it("makes an axis that covers the largest value", () => {
    expect(ticks(3_500_000)).toEqual([0, 1_000_000, 2_000_000, 3_000_000, 4_000_000]);
    expect(ticks(0)).toEqual([0, 1]);
    expect(ticks(7).at(-1)).toBeGreaterThanOrEqual(7);
  });
});

describe("fixes", () => {
  const costs = { dayRate: 1000, fixes: { A: { days: 2, monthly: 10 }, B: { days: 0.5, monthly: 0 } } };
  it("adds days at the day rate and twelve months of running cost", () => {
    expect(price(["A", "B"], costs)).toEqual({ days: 2.5, monthly: 10, firstYear: 2620 });
  });
  it("drops firmware fixes when the firmware is frozen", () => {
    expect(withoutFirmware(["A", "B"], [{ id: "A", title: "", team: "FIRMWARE" }, { id: "B", title: "", team: "CLOUD" }])).toEqual(["B"]);
  });
  it("compares sets without order", () => {
    expect(sameSet(["A", "B"], ["B", "A"])).toBe(true);
    expect(sameSet(["A"], ["B"])).toBe(false);
  });
});

it("finds the point under the pointer", () => {
  const p = [0, 10, 20].map((second) => ({ second, onDevices: 0, inQueue: 0, gone: 0 }));
  expect(nearest(p, 14)).toBe(1);
  expect(nearest(p, 99)).toBe(2);
});

it("says plainly when no fleet size helps", () => {
  expect(holds(0)).toBe("Fails at any fleet size");
  expect(holds(8900)).toBe("Holds up to about 8,900 devices");
});
