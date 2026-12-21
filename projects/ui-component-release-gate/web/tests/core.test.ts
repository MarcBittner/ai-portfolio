import { describe, expect, it } from "vitest";
import { decide, releaseVerdict } from "../gate";
import { BUDGET, Store, p75, parseBeacon } from "../../src/rum";

describe("rum", () => {
  it("p75 uses the nearest-rank percentile", () => {
    expect(p75([])).toBeNull();
    expect(p75([10, 20, 30, 40])).toBe(30);
    expect(p75([5])).toBe(5);
  });

  it("rejects malformed beacons", () => {
    expect(parseBeacon({ route: "x", metric: "FID", value: 1, variant: "baseline" })).toBeNull();
    expect(parseBeacon({ route: "x", metric: "LCP", value: -1, variant: "baseline" })).toBeNull();
    expect(parseBeacon({ route: "x", metric: "LCP", value: 1, variant: "other" })).toBeNull();
    expect(parseBeacon(null)).toBeNull();
    expect(
      parseBeacon({ route: "x", metric: "LCP", value: 1, variant: "baseline" }),
    ).not.toBeNull();
  });

  it("gates each route and build against the budget", () => {
    const s = new Store();
    for (const v of [0.01, 0.02, 0.03])
      s.add({ route: "r", metric: "CLS", value: v, variant: "baseline" });
    for (const v of [0.2, 0.3, 0.4])
      s.add({ route: "r", metric: "CLS", value: v, variant: "regressed" });
    const rows = s.summary();
    expect(rows.find((r) => r.variant === "baseline")?.status).toBe("pass");
    expect(rows.find((r) => r.variant === "regressed")?.status).toBe("fail");
    expect(BUDGET.CLS.good).toBe(0.1);
  });

  it("reset clears everything", () => {
    const s = new Store();
    s.add({ route: "r", metric: "INP", value: 100, variant: "baseline" });
    s.reset();
    expect(s.summary()).toEqual([]);
  });
});

describe("release gate", () => {
  const cands = [
    { id: "a", title: "A", broken: false },
    { id: "b", title: "B", broken: true },
  ];
  it("holds the release when any component has a violation", () => {
    const rows = decide(cands, { a: [], b: [{ rule: "label", help: "x", nodes: 1 }] });
    expect(rows.map((r) => r.verdict)).toEqual(["ship", "hold"]);
    expect(rows[1].violations).toEqual(["label"]);
    expect(releaseVerdict(rows)).toBe("hold");
  });
  it("ships only when every component is clean", () => {
    expect(releaseVerdict(decide(cands, { a: [], b: [] }))).toBe("ship");
    expect(releaseVerdict([])).toBe("hold");
  });
});
