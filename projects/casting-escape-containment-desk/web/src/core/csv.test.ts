import { describe, expect, it } from "vitest";
import { fromCsv, toCsv } from "./csv";
import { sample } from "./sample";

const text = () => toCsv(sample());

describe("the reader's own records", () => {
  it("survives a round trip", () => {
    expect(fromCsv(text())).toEqual({ data: sample(), errors: [] });
  });

  it("accepts Windows line ends, a byte order mark, quoted commas and columns in another order", () => {
    const t = text();
    t.orders = '\uFEFFpart,order,customer,qty,late_cost,released\r\nRB-118,"SO-1","Acme, plant 2",4,900,no\r\n';
    const { data, errors } = fromCsv(t);
    expect(errors).toEqual([]);
    expect(data!.orders).toEqual([{ id: "SO-1", customer: "Acme, plant 2", part: "RB-118", qty: 4, late_cost: 900, released: false }]);
  });

  it("names the table and the line of each mistake and loads nothing", () => {
    const t = text();
    const b = t.blades.split("\n");
    b[2] = b[1];
    b[3] = b[3].replace(",103,", ",x,").replace(/,\d+,HIP/, ",x,HIP");
    t.blades = b.join("\n");
    t.inspections += "\n999-1,XR-1,2026-12-10 09:00,heat_treat,accept\n101-1,XR-1,2026-13-40 09:00,polish,maybe";
    t.capability += "\nXR-9,Subsurface shrinkage,30,29";
    const { data, errors } = fromCsv(t);
    expect(data).toBeNull();
    const all = errors.join("\n");
    expect(all).toContain("blades, line 3: serial 101-1 is there twice");
    expect(all).toContain("blades, line 4: run must be a whole number");
    expect(all).toMatch(/inspections, line \d+: there is no blade 999-1/);
    expect(all).toMatch(/at must be a real time/);
    expect(all).toMatch(/after_step must be one of/);
    expect(all).toContain("hits cannot be more than trials");
  });

  it("asks for a missing column, a defect and a sane number of orders", () => {
    const t = text();
    expect(fromCsv({ ...t, checks: "station,when\nXR-1,x" }).errors[0]).toContain("checks: the first line must name the columns station, at, result");
    expect(fromCsv({ ...t, blades: t.blades.replace(",yes", ",no") }).errors.join()).toContain("at least one blade");
    const many = t.orders + Array.from({ length: 10 }, (_, i) => `\nN${i},A,RB-118,1,1,no`).join("");
    expect(fromCsv({ ...t, orders: many }).errors.join()).toContain("12 open orders");
  });

  it("names a broken blades table alone, not every inspection that points at it", () => {
    expect(fromCsv({ ...text(), blades: "" }).errors).toHaveLength(1);
  });

  it("refuses a cell too long to read on the screen", () => {
    const t = text();
    expect(fromCsv({ ...t, orders: `${t.orders}\n${"X".repeat(61)},A,RB-118,1,1,no` }).errors.join())
      .toContain("orders, line 6: order is longer than 60 characters");
  });

  it("takes back its own work after entries pushed a table over the upload limit", () => {
    const t = text();
    const row = t.checks.split("\n")[1];
    t.checks += `\n${Array(2000).fill(row).join("\n")}`;
    expect(fromCsv(t).errors.join()).toContain("at most 2000 rows");
    expect(fromCsv(t, false).data!.checks.length).toBeGreaterThan(2000);
  });
});
