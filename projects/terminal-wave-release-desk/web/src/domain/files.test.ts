import { describe, expect, it } from "vitest";
import { day, showDay } from "./dates";
import { check } from "./load";
import { readActivity, readInbound, readStandards, readWarehouse, readWaves } from "./files";
import { cell } from "./csv";

describe("reading the reader's own files", () => {
  it("takes tabs, quotes, a byte order mark and other column names", () => {
    const r = readWarehouse('\uFEFFSerial Number\tDevice Model\tStock Status\tFW\tKey\tDate\n"1002-0030 1"\tc20\tReady to ship\t5.10\tKEY-7\t1/4/2027\n');
    expect(r.error).toBeNull();
    expect(r.data.rows[0]).toMatchObject({ serial: "100200301", model: "C20", status: "READY", movedOn: day("2027-01-04") });
  });
  it("refuses a file without the columns it needs, by name", () => {
    expect(readWarehouse("serial,model\n1,2\n").error).toContain("status");
    expect(readWarehouse("").error).toBeTruthy();
    expect(readWarehouse("serial,model,status\n").error).toBeTruthy();
  });
  it("names a serial that a spreadsheet rounded, and keeps it as a line that cannot be proven", () => {
    const r = readWarehouse("serial,model,status\n1.00E+11,C20,READY\n");
    expect(r.data.unreadable).toEqual([{ line: 2, raw: "1.00E+11", model: "C20", ready: true }]);
    expect(r.problems[0].text).toContain("rounded");
  });
  it("reports a status it does not know and does not count the row as stock", () => {
    const r = readWarehouse("serial,model,status\n100200301,C20,MAYBE\n");
    expect(r.data.rows).toEqual([]);
    expect(r.problems[0]).toMatchObject({ line: 2 });
  });
  it("reports an activity date it cannot read", () => {
    expect(readActivity("serial,merchant,last_sale\n100200301,M-1,2027-02-30\n").problems[0].text).toContain("2027-02-30");
  });
  it("reads waves and refuses nonsense numbers", () => {
    const head = "wave,business_unit,needs,merchants,confirmed,certified_week,promised_week,closed_weeks,delay_cost,miss_cost\n";
    const ok = readWaves(`${head}Golf,Golf clubs,C20:60 P60:40,52,51,1,1,7-8,"$2,400",30000\n`);
    expect(ok.data[0]).toMatchObject({ id: "Golf", needs: { C20: 60, P60: 40 }, closedWeeks: [7, 8], delayCost: 2400 });
    expect(readWaves(`${head}Golf,x,C20:-3,52,51,1,1,,1,1\n`).problems).toHaveLength(1);
    expect(readWaves(`${head}Golf,x,C20:3,52,60,1,1,,1,1\n`).problems[0].text).toContain("confirmed");
    expect(readWaves(`${head}Golf,x,C20:3,5,5,1,1,,1,1\nGolf,x,C20:3,5,5,1,1,,1,1\n`).problems[0].text).toContain("twice");
  });
  it("refuses more waves than it can plan exactly", () => {
    const rows = Array.from({ length: 11 }, (_, i) => `W${i},x,C20:3,5,5,1,1,,1,1`).join("\n");
    expect(readWaves(`wave,business_unit,needs,merchants,confirmed,certified_week,promised_week,closed_weeks,delay_cost,miss_cost\n${rows}`).error).toContain("10");
  });
  it("reads standards and inbound orders", () => {
    expect(readStandards("model,min_firmware,key_profile,swaps_per_week,resupply_weeks,unit_cost\nC20,5.10,K,6,3,240\n").data.C20.swapsPerWeek).toBe(6);
    expect(readInbound("order,model,units,week\nPO-1,C20,80,4\nPO-2,C20,80,zz\n")).toMatchObject({ data: [{ order: "PO-1", week: 4 }], problems: [{ line: 3 }] });
  });
});

it("dates", () => {
  expect(showDay(day("2027-01-11")!)).toBe("Jan 11");
  expect(day("13/40/2027")).toBeNull();
});

it("a downloaded cell cannot run as a formula", () => {
  expect(cell("=1+1")).toBe("'=1+1");
  expect(cell('a,"b"')).toBe('"a,""b"""');
});

it("a file in which no row can be used is refused, and a strange status is only a strange status", () => {
  const head = "serial,model,status\n";
  expect(check("warehouse", `${head}1234567,C20,wibble\n`).error).toBe("No row could be read.");
  expect(check("standards", "model,min_firmware,key_profile,swaps_per_week,resupply_weeks,unit_cost\nC20,1,K,x,1,1\n").error).toBe("No row could be read.");
  expect(check("warehouse", `${head}1234567,C20,ready\n1234568,C20,constructor\n`)).toMatchObject({ error: null, problems: [{ line: 3 }] });
  expect(check("register", "serial,model,state\n1234567,C20,constructor\n").data).toMatchObject([{ state: "UNCLEAR" }]);
});

it("a wave name too long for the screen is reported", () => {
  const row = `${"L".repeat(61)},P60:5,3,3,1,1,10,10\n`;
  const read = check("waves", `wave,needs,merchants,confirmed,certified_week,promised_week,delay_cost,miss_cost\nA,P60:5,3,3,1,1,10,10\n${row}`);
  expect(read).toMatchObject({ error: null, problems: [{ line: 3 }] });
});
