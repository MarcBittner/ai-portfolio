import { describe, expect, it } from "vitest";
import type { NodePrice } from "./api";
import { clock, heat, signed, visible } from "./format";

const node = (code: string, zone: NodePrice["zone"], gap: number) => ({ code, zone, gap }) as NodePrice;

describe("price formatting", () => {
  it("signs gaps and reads market time without shifting time zones", () => {
    expect(signed(12.5)).toBe("+$12.50");
    expect(signed(-3)).toBe("-$3.00");
    expect(clock("2026-07-14T17:30:00")).toBe("Jul 14, 17:30");
  });
  it("colours negative prices blue and caps at full strength", () => {
    expect(heat(-500, 100)).toBe("rgb(37,99,235)");
    expect(heat(0, 100)).toBe("rgb(203,213,225)");
    expect(heat(500, 100)).toBe("rgb(220,38,38)");
  });
  it("filters by zone and text, and ranks by size of the gap either way", () => {
    const nodes = [node("CST_A", "Coast", 5), node("CST_B", "Coast", -40), node("WST_A", "West", 90)];
    expect(visible(nodes, "Coast", "", "gap").map((n) => n.code)).toEqual(["CST_B", "CST_A"]);
    expect(visible(nodes, "All", "wst", "gap").map((n) => n.code)).toEqual(["WST_A"]);
  });
});
