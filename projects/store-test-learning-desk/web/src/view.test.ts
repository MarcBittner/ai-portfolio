import { describe, expect, it } from "vitest";
import type { Store } from "./types";
import { money, pct, place, preset, span } from "./view";

const store: Store = { name: "Home 1", vertical: "Home", shared: true, assumed: false, monthly_visitors: 300000,
  conversion: 0.02, order_value: 100, margin: 0.4 };

describe("numbers a reader sees", () => {
  it("signs percentages and never prints minus zero", () => {
    expect(pct(0.0431)).toBe("+4.3%");
    expect(pct(-0.031)).toBe("−3.1%");
    expect(pct(-0.0001)).toBe("0.0%");
  });
  it("rounds money to what the estimate can carry", () => {
    expect(money(62542)).toBe("$62,500");
    expect(money(-520)).toBe("−$520");
  });
  it("keeps marks on the bar", () => {
    expect(place(5, 0, 10)).toBe(50);
    expect(place(99, 0, 10)).toBe(100);
    const [lo, hi] = span([0.01]);
    expect(lo).toBeLessThan(0);
    expect(hi).toBeGreaterThan(0.02);
  });
});

describe("filled-in results", () => {
  it("matches four weeks of this store by hand", () => {
    // 10,000 a day, half see the page, 28 days, two versions: 70,000 each, 1,400 orders at 2%.
    expect(preset("flat", store, 0.5)).toEqual({ planned_visitors: 140000, visitors_a: 70000, orders_a: 1400, visitors_b: 70000, orders_b: 1400 });
    expect(preset("win", store, 0.5).orders_b).toBe(1526);
    expect(preset("broken", store, 0.5).visitors_b).toBe(63000);
  });
});
