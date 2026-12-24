import { describe, expect, it } from "vitest";
import { acceptProblem, analyze, lowerBound } from "./engine";
import type { Blade, Dataset, Inspection, Settings, Step } from "./types";

const S: Settings = {
  mode: "shrink", oneIn: 4, wrongCallPct: 10, station: "CT", hours: 8, hoursPerBlade: 0.5, removed: [],
};

function blade(serial: string, over: Partial<Blade> = {}): Blade {
  return {
    serial, part: "P", heat: "H1", shell: "S1", furnace: "F1", run: 1, hip: "L1", heat_treat: "T1",
    location: "in_house", customer: "", reported: false, ...over,
  };
}
const accept = (serial: string, station = "CT", at = "2026-01-10 10:00", after: Step = "heat_treat"): Inspection =>
  ({ serial, station, at, after, result: "accept" });

function data(blades: Blade[], inspections: Inspection[], steps: Step[], over: Partial<Dataset> = {}): Dataset {
  return {
    blades, inspections, orders: [],
    checks: ["CT", "XR"].map((station) => ({ station, at: "2026-01-01 08:00", result: "pass" as const })),
    capability: [
      { station: "CT", mode: "shrink", hits: 29, trials: 29 },
      { station: "XR", mode: "shrink", hits: 29, trials: 29 },
    ],
    causes: steps.map((step) => ({ mode: "shrink", step })),
    ...over,
  };
}
const status = (d: Dataset, s = S) => Object.fromEntries(analyze(d, s).blades.map((b) => [b.serial, b.status]));
const bad = blade("BAD", { location: "shipped", customer: "A", reported: true });
const many = (n: number, over: Partial<Blade> = {}, prefix = "g") =>
  Array.from({ length: n }, (_, i) => blade(`${prefix}${i + 1}`, over));

describe("demonstrated detection, one-sided 95% lower bound", () => {
  // With no miss the bound is 0.05^(1/n). The standard 90/95 table needs 29 of 29, or 45 of 46, or 59 of 61.
  it("matches the closed form and the 90/95 table", () => {
    expect(lowerBound(29, 29)).toBeCloseTo(0.05 ** (1 / 29), 9);
    expect(lowerBound(28, 28)).toBeLessThan(0.9);
    expect(lowerBound(45, 46)).toBeGreaterThanOrEqual(0.9);
    expect(lowerBound(44, 45)).toBeLessThan(0.9);
    expect(lowerBound(59, 61)).toBeGreaterThanOrEqual(0.9);
    expect(lowerBound(58, 60)).toBeLessThan(0.9);
    expect(lowerBound(0, 10)).toBe(0);
  });

  it("solves the one-miss equation p^30 + 30 p^29 (1-p) = 0.05", () => {
    const p = lowerBound(29, 30);
    expect(p ** 30 + 30 * p ** 29 * (1 - p)).toBeCloseTo(0.05, 8);
  });
});

describe("ruling out a batch", () => {
  // POD 0.9019, one in four: each clean blade multiplies the chance by 1 - 0.2255 = 0.7745.
  // 0.7745^9 = 0.1003 is not enough, 0.7745^10 = 0.0777 is.
  it("needs ten clean blades at 29 of 29, not nine", () => {
    const run = (n: number) => {
      const g = many(n);
      return analyze(data([bad, ...g], g.map((b) => accept(b.serial)), ["shell"]), S).causes[0];
    };
    expect(run(9).chance).toBeCloseTo(0.1003, 3);
    expect(run(9).cleared).toBe(false);
    expect(run(9).needed).toBe(1);
    expect(run(10).chance).toBeCloseTo(0.0777, 3);
    expect(run(10).cleared).toBe(true);
  });

  it("a second defect in the batch keeps it open whatever else is clean", () => {
    const g = many(20);
    const d = data([bad, ...g, blade("BAD2")], g.map((b) => accept(b.serial)), ["shell"]);
    d.inspections.push({ ...accept("BAD2"), result: "reject" });
    expect(analyze(d, S).causes[0].cleared).toBe(false);
  });

  it("holds unproven blades in the batch, tells the customer about shipped ones, leaves others alone", () => {
    const d = data(
      [bad, blade("a"), blade("b", { location: "shipped", customer: "A" }), blade("c"), blade("d", { shell: "S2" })],
      [accept("c"), accept("d", "XR")], ["shell"],
    );
    expect(status(d)).toEqual({ BAD: "defect", a: "hold", b: "notify", c: "free", d: "free" });
  });
});

describe("an inspection only counts when it could have seen the defect", () => {
  it("does not count when it was done before the step that made the defect", () => {
    const d = data([bad, blade("a")], [accept("a", "CT", "2026-01-10 10:00", "hip")], ["heat_treat"]);
    expect(status(d).a).toBe("hold");
    expect(status(data(d.blades, d.inspections, ["hip"])).a).toBe("free");
  });

  it("voids every accept between the last good check and the failed one", () => {
    const d = data([bad, blade("a"), blade("b")],
      [accept("a", "CT", "2026-01-05 10:00"), accept("b", "CT", "2026-01-07 10:00")], ["shell"]);
    d.checks.push({ station: "CT", at: "2026-01-06 08:00", result: "pass" });
    expect(status(d)).toMatchObject({ a: "free", b: "free" });
    d.checks.push({ station: "CT", at: "2026-01-08 08:00", result: "fail" });
    expect(status(d)).toMatchObject({ a: "free", b: "hold" });
    expect(d.inspections.map((i) => acceptProblem(d, "shrink", i))).toEqual(["", "void, no good check covers it"]);
    expect(acceptProblem(d, "crack", d.inspections[0])).toContain("not been shown");
  });

  it("counts an escape as a miss, so 29 of 29 becomes 29 of 30 and the station loses 90/95", () => {
    const d = data([bad, blade("a")], [accept("BAD", "XR"), accept("a", "XR")], ["shell"]);
    const xr = analyze(d, S).stations.find((s) => s.station === "XR")!;
    expect([xr.hits, xr.trials, xr.qualified]).toEqual([29, 30, false]);
    expect(xr.bound).toBeCloseTo(0.8514, 3);
    expect(status(d).a).toBe("hold");
  });

  it("does not blame the technique for a miss the failed check already explains", () => {
    const d = data([bad], [accept("BAD", "XR")], ["shell"]);
    d.checks.push({ station: "XR", at: "2026-01-11 08:00", result: "fail" });
    expect(analyze(d, S).stations.find((s) => s.station === "XR")!.trials).toBe(29);
  });

  it("holds a blade outside every suspect batch when its only accept is void", () => {
    const d = data([bad, blade("a", { shell: "S2" }), blade("b", { shell: "S2", location: "shipped", customer: "B" })],
      [accept("a", "XR"), accept("b", "XR")], ["shell"]);
    expect(status(d)).toMatchObject({ a: "free", b: "closed" });
    d.checks.push({ station: "XR", at: "2026-01-11 08:00", result: "fail" });
    expect(status(d)).toMatchObject({ a: "hold", b: "notify" });
  });
});

describe("furnace drift window", () => {
  const runs = (clean: Record<number, number>, defects: number[] = [4]) => {
    const blades: Blade[] = [];
    const insp: Inspection[] = [];
    for (let run = 1; run <= 7; run++) {
      for (let i = 1; i <= 8; i++) {
        const isBad = i === 1 && defects.includes(run);
        blades.push(blade(`${run}-${i}`, { run, reported: isBad }));
        if (!isBad && i <= (clean[run] ?? 0) + (defects.includes(run) ? 1 : 0)) insp.push(accept(`${run}-${i}`));
      }
    }
    return analyze(data(blades, insp, ["furnace"]), S).causes[0];
  };

  it("reaches every run when nothing is proven clean", () => {
    expect(runs({}).runs).toEqual([1, 2, 3, 4, 5, 6, 7]);
  });

  it("stops where ten clean blades have added up, going each way from the failed run", () => {
    // Forward: run 5 gives 8 clean (0.129), run 6 adds 2 (0.078), so the drift cannot have lasted through run 6.
    expect(runs({ 5: 8, 6: 2 }).runs).toEqual([1, 2, 3, 4, 5]);
    // Clean blades in the failed run count for both directions.
    expect(runs({ 4: 5, 3: 5, 5: 5 }).runs).toEqual([4]);
  });

  it("is ruled out when a run holds one defect among enough clean blades, and starts again at a second defect", () => {
    const d = data(
      [blade("x", { reported: true }), ...many(10), blade("far", { run: 2 })],
      many(10).map((b) => accept(b.serial)), ["furnace"],
    );
    expect(analyze(d, S).causes[0]).toMatchObject({ cleared: true, runs: [] });
    // Run 6 is also bad, so clean evidence between 4 and 6 cannot cut run 6 or 7 loose.
    expect(runs({ 5: 5 }, [4, 6]).runs).toEqual([1, 2, 3, 4, 5, 6, 7]);
  });
});

describe("a cause taken off by hand", () => {
  it("frees its blades but is reported as a judgement, not as evidence", () => {
    const d = data([bad, blade("a")], [accept("a", "XR")], ["shell"], {
      capability: [{ station: "XR", mode: "shrink", hits: 10, trials: 10 }],
    });
    expect(status(d).a).toBe("hold");
    const a = analyze(d, { ...S, removed: ["shell"] });
    expect(a.blades.find((b) => b.serial === "a")!.status).toBe("free");
    expect(a.causes[0]).toMatchObject({ byHand: true, cleared: false });
  });
});
