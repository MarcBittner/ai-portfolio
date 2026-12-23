import { describe, expect, it } from "vitest";
import type { Gauge, State } from "./types";
import { attention, chart, rise } from "./view";

const gauge: Gauge = {
  id: "G", name: "G", action_ft: 10, flood_ft: 14, stage: 12, status: "action",
  series: [8, 9, 12].map((stage) => ({ time: "14:00", stage, rain: 0 })),
  geom: { coordinates: [0, 0] },
};
const state = { gauges: [gauge], warnings: [], cell: { gust_mph: 40 } } as unknown as State;

describe("view", () => {
  it("measures how far a river rose", () => expect(rise(gauge)).toBe(4));

  it("asks for a warning until one is active", () => {
    expect(attention(state)[0]).toContain("action stage");
    const warned = { ...state, warnings: [{ hazard: "flood", status: "active" }] } as unknown as State;
    expect(attention(warned)).toEqual([]);
  });

  it("puts higher water higher on the chart", () => {
    const c = chart(gauge, 100, 100);
    expect(c.floodY).toBeLessThan(c.actionY);
    expect(c.line.split(" ")).toHaveLength(3);
  });
});
