import { describe, expect, it } from "vitest";
import { readActivity, readRegister, readStandards, readWarehouse } from "./files";
import { type Decisions, NO_DECISIONS, reconcile, supplyByWeek } from "./reconcile";
import { DEFAULT_RULES } from "./rules";
import { day } from "./dates";

const TODAY = day("2027-01-11")!;
const STANDARDS = "model,min_firmware,key_profile,swaps_per_week,resupply_weeks,unit_cost\nC20,5.10,KEY-7,6,3,240\n";
const W = "serial,model,status,firmware,key_profile,bin,moved_on,certificate\n";
const R = "serial,model,state,merchant,since\n";
const A = "serial,merchant,last_sale,tamper\n";

function run(w: string, r: string, a = "", decisions: Partial<Decisions> = {}) {
  return reconcile({
    warehouse: readWarehouse(W + w).data,
    register: readRegister(R + r).data,
    activity: readActivity(A + a).data,
    standards: readStandards(STANDARDS).data,
    rules: DEFAULT_RULES,
    today: TODAY,
    decisions: { ...NO_DECISIONS, ...decisions },
  });
}
const codes = (r: ReturnType<typeof run>, serial: string) => r.units.find((u) => u.serial === serial)!.findings.map((f) => f.code);
const GOOD_W = "100200301,C20,READY,5.10,KEY-7,A1,2027-01-04,\n";
const GOOD_R = "100200301,C20,STOCK,,2027-01-04\n";

describe("a terminal is stock only when every record agrees", () => {
  it("counts a clean unit", () => {
    const r = run(GOOD_W, GOOD_R);
    expect(r.models.C20).toMatchObject({ reported: 1, usable: 1 });
  });

  it("blocks a unit that made a sale after it was put on the shelf", () => {
    const r = run(GOOD_W, GOOD_R, "100200301,M-1,2027-01-05,");
    expect(codes(r, "100200301")).toEqual(["trading-on-shelf"]);
    expect(r.models.C20.usable).toBe(0);
  });

  it("does not block a unit whose last sale was before or on the day it was shelved", () => {
    expect(run(GOOD_W, GOOD_R, "100200301,M-1,2027-01-04,").models.C20.usable).toBe(1);
    expect(run(GOOD_W, GOOD_R, "100200301,M-1,2026-12-20,").models.C20.usable).toBe(1);
  });

  it("blocks a stolen unit on the shelf, and no fix brings it back", () => {
    const r = run(GOOD_W, "100200301,C20,STOLEN,,2026-12-01\n", "", { fixes: ["firmware", "key", "inspect"] });
    expect(codes(r, "100200301")[0]).toBe("flagged-on-shelf");
    expect(supplyByWeek(r).C20 ?? Array(9).fill(0)).toEqual(Array(9).fill(0));
  });

  it("ranks a stolen unit that is taking payments above everything else", () => {
    const r = run(GOOD_W, "100200301,C20,STOLEN,,2026-12-01\n", "100200301,M-9,2027-01-08,");
    expect(codes(r, "100200301")[0]).toBe("flagged-trading");
  });

  it("does not raise a stolen unit whose last sale came before the theft", () => {
    const r = run("", "100200301,C20,STOLEN,M-1,2026-12-01\n", "100200301,M-1,2026-11-30,");
    expect(codes(r, "100200301")).toEqual([]);
  });

  it("flags one serial selling at two merchants within a day", () => {
    const r = run("", "100200301,C20,LIVE,M-1,2026-06-01\n", "100200301,M-1,2027-01-08,\n100200301,M-2,2027-01-09,");
    expect(codes(r, "100200301")[0]).toBe("two-places");
    const moved = run("", "100200301,C20,LIVE,M-2,2026-06-01\n", "100200301,M-1,2027-01-02,\n100200301,M-2,2027-01-09,");
    expect(codes(moved, "100200301")).toEqual([]);
  });

  it("compares firmware as numbers, not text", () => {
    const row = (fw: string) => `100200301,C20,READY,${fw},KEY-7,A1,2027-01-04,\n`;
    expect(codes(run(row("5.9"), GOOD_R), "100200301")).toEqual(["old-firmware"]);
    expect(codes(run(row("v5.10.0"), GOOD_R), "100200301")).toEqual([]);
    expect(codes(run(row(""), GOOD_R), "100200301")).toEqual(["old-firmware"]);
  });

  it("holds a unit the register describes in words it does not know", () => {
    const r = run(GOOD_W, "100200301,C20,SEE NOTES,,2027-01-04\n", "", { fixes: ["inspect"] });
    expect(codes(r, "100200301")).toEqual(["register-unclear"]);
    expect(r.models.C20.usable).toBe(0);
  });

  it("matches a serial that lost its leading zeros in a spreadsheet", () => {
    const r = run("12345678,C20,READY,5.10,KEY-7,A1,2027-01-04,\n", "0012345678,C20,STOCK,,2027-01-04\n");
    expect(r.units).toHaveLength(1);
    expect(r.units[0]).toMatchObject({ serial: "0012345678", state: "usable", zerosLost: true });
  });
});

describe("fixes", () => {
  const badKey = "100200301,C20,READY,5.9,KEY-3,A1,2027-01-04,\n";
  it("needs every fault fixed, and takes the longest one", () => {
    expect(run(badKey, GOOD_R, "", { fixes: ["key"] }).units[0].state).toBe("blocked");
    const both = run(badKey, GOOD_R, "", { fixes: ["key", "firmware"] });
    expect(both.units[0]).toMatchObject({ state: "fixing", fromWeek: 3 });
    expect(supplyByWeek(both).C20).toEqual([0, 0, 0, 1, 0, 0, 0, 0, 0]);
  });
});

describe("a bin count settles a conflict", () => {
  const twice = GOOD_W + GOOD_W;
  it("holds both lines of a serial listed twice until it is counted", () => {
    const r = run(twice, GOOD_R);
    expect(r.models.C20).toMatchObject({ reported: 2, usable: 0 });
    expect(r.models.C20.causes.duplicate).toBe(2);
  });
  it("found once: one terminal, one false line", () => {
    const r = run(twice, GOOD_R, "", { counts: { "100200301": "found" } });
    expect(r.models.C20).toMatchObject({ reported: 2, usable: 1 });
    expect(r.models.C20.causes.duplicate).toBe(1);
  });
  it("found in the bin while selling elsewhere becomes a security case", () => {
    const r = run(GOOD_W, GOOD_R, "100200301,M-1,2027-01-05,", { counts: { "100200301": "found" } });
    expect(codes(r, "100200301")[0]).toBe("two-places");
    expect(r.models.C20.usable).toBe(0);
  });
  it("not in the bin: off the shelf", () => {
    const r = run(GOOD_W, GOOD_R, "100200301,M-1,2027-01-05,", { counts: { "100200301": "missing" } });
    expect(r.models.C20.causes["not-in-bin"]).toBe(1);
  });
});

describe("records away from the shelf", () => {
  it("names missing, silent, overdue, moved and undocumented units", () => {
    const r = run(
      "200000002,C20,SHIPPED,5.10,KEY-7,,2026-12-20,\n200000005,C20,SCRAPPED,5.10,KEY-7,,2026-12-20,\n",
      "200000001,C20,STOCK,,2026-12-01\n200000002,C20,LIVE,M-2,2026-12-20\n200000003,C20,RETURNING,M-3,2026-12-01\n" +
        "200000004,C20,LIVE,M-4,2026-06-01\n200000005,C20,RETIRED,,2026-12-20\n",
      "200000004,M-44,2027-01-10,\n200000006,M-6,2027-01-10,\n",
    );
    expect(Object.fromEntries(r.units.map((u) => [u.serial, u.findings[0]?.code]))).toEqual({
      "200000001": "missing",
      "200000002": "shipped-silent",
      "200000003": "return-overdue",
      "200000004": "moved-merchant",
      "200000005": "no-certificate",
      "200000006": "unknown-trading",
    });
  });
});

it("every reported line ends in exactly one place", () => {
  const r = run(
    GOOD_W + GOOD_W + "1.23E+11,C20,READY,5.10,KEY-7,A2,2027-01-04,\n100200399,C20,READY,5.10,KEY-7,A2,2027-01-04,\n",
    GOOD_R,
  );
  const m = r.models.C20;
  expect(m.reported).toBe(4);
  expect(m.causes).toEqual({ duplicate: 2, unreadable: 1, "not-in-register": 1 });
  expect(m.usable + m.fixing + Object.values(m.causes).reduce((a, b) => a + b, 0)).toBe(4);
});

it("a unit the warehouse also calls scrapped never comes back as stock, even when it is counted in the bin", () => {
  const both = GOOD_W + "100200301,C20,SCRAPPED,,,,2027-01-02,\n";
  for (const counts of [{}, { "100200301": "found" }] as Decisions["counts"][]) {
    const r = run(both, GOOD_R, "", { counts });
    expect(codes(r, "100200301")).toContain("flagged-on-shelf");
    expect(r.models.C20.usable).toBe(0);
  }
});
