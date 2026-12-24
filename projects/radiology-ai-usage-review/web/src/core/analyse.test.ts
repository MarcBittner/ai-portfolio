import { describe, expect, it } from "vitest";
import { analyse, outcome } from "./analyse";
import { NOT_OPENED, NOT_SENT, settings, START, studies, study } from "./fixtures";
import { dayOf } from "./dates";

describe("where one study drops out", () => {
  it("counts it at the first step it fails", () => {
    const t = START;
    expect(outcome(study(0))).toBe("used");
    expect(outcome(study(0, NOT_SENT))).toBe("not_sent");
    expect(outcome(study(0, { result: null, opened: null, status: "REJECTED" }))).toBe("no_result");
    expect(outcome(study(0, { result: t + 111, opened: t + 120 }))).toBe("late");
    expect(outcome(study(0, NOT_OPENED))).toBe("not_opened");
    // Opened, but only after the report was signed: it could not have informed the report.
    expect(outcome(study(0, { opened: t + 111 }))).toBe("not_opened");
  });
});

describe("the two percentages", () => {
  it("differ because they divide by different studies", () => {
    // 100 eligible: 30 never sent, 1 rejected, 9 late, 20 unopened, 40 used. 5 children and 2 knees do not count.
    const a = analyse(studies([30, NOT_SENT], [1, { result: null, opened: null, status: "REJECTED" }],
      [9, { result: START + 60 * 1440, opened: null }], [20, NOT_OPENED], [40, {}],
      [5, { age: 7 }], [2, { description: "XR Knee" }], [3, { signed: null, opened: null, reader: "" }]), settings());
    expect(a.eligible).toBe(100);
    expect(a.lost).toEqual({ not_sent: 30, no_result: 1, late: 9, not_opened: 20 });
    expect(a.used).toBe(40);
    expect(a.usedShare).toBeCloseTo(0.4);
    // Received by the AI: 70 eligible sent + 5 + 2 + 3 unreported = 80, of which 79 came back.
    expect(a.supplierShare).toBeCloseTo(79 / 80);
    expect(a.leftOut).toEqual({ child: 5, notInScope: 2, unreported: 3 });
  });

  it("matches scope words as whole words", () => {
    const a = analyse(studies([1, { description: "XR Chest CT planning" }], [1, { description: "XR CHEST pectus" }]), settings());
    expect(a.eligible).toBe(1);
  });
});

describe("finding the cause", () => {
  it("names the one description that is never sent", () => {
    // mobile 40 of 40 lost, everything else 2 of 100.
    const a = analyse(studies([40, { ...NOT_SENT, description: "XR Chest mobile" }], [2, NOT_SENT], [98, {}]), settings());
    expect(a.causes).toHaveLength(1);
    expect(a.causes[0]).toMatchObject({ step: "not_sent", segment: { dimension: "description", value: "XR Chest mobile" },
      total: 40, lost: 40, restTotal: 100, restLost: 2, sameAs: [] });
  });

  it("says so when a device and a description pick out the same studies", () => {
    const a = analyse(studies([40, { ...NOT_SENT, description: "XR Chest mobile", device: "MOB-1" }], [98, {}]), settings());
    expect(a.causes[0].sameAs).toEqual([{ dimension: "device", value: "MOB-1" }]);
  });

  it("finds a second cause behind the first", () => {
    const a = analyse(studies([60, { ...NOT_SENT, description: "XR Chest mobile" }], [30, { ...NOT_SENT, device: "DR-9" }], [100, {}]), settings());
    expect(a.causes.map((c) => c.segment.value)).toEqual(["XR Chest mobile", "DR-9"]);
  });

  it("names no cause when the loss is spread evenly", () => {
    const a = analyse(studies([20, NOT_SENT], [20, { ...NOT_SENT, device: "DR-2" }], [40, {}], [40, { device: "DR-2" }]), settings());
    expect(a.causes).toEqual([]);
    expect(a.unexplained.not_sent).toBe(40);
  });

  it("dates a new name from the first day it appears", () => {
    const first = dayOf(START) + 20;
    const list = [...studies([140, {}]), ...Array.from({ length: 40 }, (_, i) => study(500 + i,
      { ...NOT_SENT, description: "XR Chest mobile", acquired: (first + (i % 8)) * 1440 + 600, signed: (first + 9) * 1440 }))];
    expect(analyse(list, settings()).causes[0].onset).toEqual({ kind: "first_seen", day: first });
  });

  it("dates the day a device stopped", () => {
    const broke = dayOf(START) + 14;
    const list = studies([280, {}]).concat(Array.from({ length: 140 }, (_, i) => {
      const s = study(1000 + i, { device: "DR-9" });
      return dayOf(s.acquired) >= broke ? { ...s, ...NOT_SENT } : s;
    }));
    expect(analyse(list, settings()).causes[0].onset).toEqual({ kind: "changed", day: broke, before: 0, after: 1 });
  });
});
