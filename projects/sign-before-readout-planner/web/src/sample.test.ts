import { describe, expect, it } from "vitest";
import { faults, slip } from "./model";
import { solve } from "./plan";
import { sample } from "./sample";
import { fromCsv, toCsv } from "./table";
import { changes, note, whyChoice, whyDate } from "./words";

const MONDAY = "2027-01-04";
const x = sample(MONDAY);
const base = solve(x, MONDAY);
const row = (name: string, p = base) => p.rows.find((r) => r.name.startsWith(name))!;

describe("the sample", () => {
  it("signs four contracts before the result and keeps two for later", () => {
    expect(faults(x, MONDAY)).toEqual([]);
    const names = (...c: string[]) => base.rows.filter((r) => c.includes(r.choice)).map((r) => r.name);
    expect(names("sign", "exit")).toEqual(["Submission publishing (RIM)", "Electronic batch records", "Customer master data", "Promotional material review"]);
    expect(names("after")).toEqual(["Field force CRM with sample tracking", "Serial numbers and product tracing"]);
    expect(base.complete).toBe(true);
  });
  it("matches the sums done by hand", () => {
    // Submission publishing: 11 of 21 paid weeks before the result, 30,000 + 380,000 * 11/21.
    expect(row("Submission").lossIfFail).toBeCloseTo(30_000 + (380_000 * 11) / 21);
    // Batch records: signed in week 18, 12 of 42 paid weeks before week 30.
    expect(row("Electronic").lossIfFail).toBeCloseTo(150_000 + (1_600_000 * 12) / 42);
  });
  it("signs the cheap review tool early only because one person validates everything", () => {
    expect(row("Promotional").why).toEqual({ kind: "seat", name: "Quality documents and training (eQMS)" });
    expect(row("Promotional", solve({ ...x, seats: 2 }, MONDAY)).choice).toBe("after");
  });
  it("a second validation lead pays only when the result comes early", () => {
    const saves = (y: typeof x) => solve(y, MONDAY).cost - solve({ ...y, seats: 2 }, MONDAY).cost;
    expect(saves(x)).toBeLessThan(x.seatPrice);
    expect(saves({ ...x, dates: slip(x.dates, -8) })).toBeGreaterThan(x.seatPrice);
  });
  it("says why a cheap system goes first", () => {
    const s = x.systems.find((y) => y.name.startsWith("Promotional"))!;
    expect(whyChoice(row("Promotional"), s, x)).toContain("so that the validation lead is free for Quality documents");
  });
  it("lists what a change moves", () => {
    const later = solve({ ...x, dates: slip(x.dates, 12) }, MONDAY);
    const list = changes(base, later, MONDAY);
    expect(list.find((c) => c.name.startsWith("Promotional"))!.text).toContain("Do not sign yet");
    expect(changes(base, base, MONDAY)).toEqual([]);
  });
  it("writes a reason for each row and a note with the total", () => {
    for (const r of base.rows) {
      const s = x.systems.find((y) => y.name === r.name)!;
      expect(whyChoice(r, s, x) + whyDate(r, s, MONDAY)).not.toMatch(/undefined|NaN|null/);
    }
    const text = note(x, base, MONDAY, null);
    expect(text).toContain("$" + Math.round(base.lossIfFail).toLocaleString("en-US"));
    expect(text).not.toMatch(/undefined|NaN|null/);
  });
});

describe("a pasted list", () => {
  it("survives the way out and back", () => expect(fromCsv(toCsv(x.systems))).toEqual({ systems: x.systems, errors: [] }));
  it("reads tabs from a spreadsheet and amounts with commas", () => {
    const tabs = toCsv(x.systems.slice(0, 1)).replace(/,/g, "\t").replace("90000", "$90,000");
    expect(fromCsv(tabs).systems[0].license).toBe(90_000);
  });
  it("names the line and column of a fault", () => {
    const { errors } = fromCsv(toCsv(x.systems).replace("Submission publishing (RIM),Drug application filed,8", "Submission publishing (RIM),Someday,eight"));
    expect(errors).toHaveLength(2);
    expect(errors[0]).toMatch(/^Line 5 \(Submission publishing \(RIM\)\): "needed by"/);
  });
  it("refuses text that is no list", () => expect(fromCsv("hello").errors[0]).toContain("must name the columns"));
  it("finds circles, unknown names and dates in the wrong order", () => {
    const loop = x.systems.map((s) => (s.name.startsWith("Single") ? { ...s, after: ["Finance system (ERP)"] } : s));
    expect(faults({ ...x, systems: loop }, MONDAY)[0]).toContain("circle");
    expect(faults({ ...x, systems: [{ ...x.systems[0], after: ["Ghost"] }] }, MONDAY)[0]).toContain("Ghost");
    expect(faults({ ...x, dates: { ...x.dates, launch: x.dates.lock } }, MONDAY)[0]).toContain("Launch cannot come before");
  });
});
