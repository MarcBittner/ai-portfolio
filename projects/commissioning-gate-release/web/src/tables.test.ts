import { describe, expect, it } from "vitest";
import { toCsv, parseCsv } from "./csv";
import { sample } from "./sample";
import { check, COLUMNS, Problems, readTables, writeTable, type TableName } from "./tables";

const texts = () => Object.fromEntries(Object.keys(COLUMNS).map((t) => [t, writeTable(sample(), t as TableName)])) as Record<TableName, string>;
const problems = (change: (t: Record<TableName, string>) => void) => {
  const t = texts(); change(t);
  try { readTables(sample(), t); } catch (e) { if (e instanceof Problems) return e.list.join("\n"); throw e; }
  return "";
};

describe("the reader's own tables", () => {
  it("come back the same after a download and an upload", () => {
    expect(readTables(sample(), texts())).toEqual(sample());
  });
  it("may be pasted from a spreadsheet, with tabs, and may hold commas and quotes", () => {
    const t = texts();
    t.people = parseCsv(t.people).map((r) => r.cells.join("\t")).join("\r\n");
    expect(readTables(sample(), t).people).toEqual(sample().people);
    expect(parseCsv(toCsv([['a, "b"', "c\nd"]]))[0].cells).toEqual(['a, "b"', "c\nd"]);
  });
  it("name the table, the line and the reason", () => {
    expect(problems((t) => { t.gates = t.gates.replace("900,", "lots,"); })).toContain('gates: Line 2: crew_rate must be a number, not "lots".');
    expect(problems((t) => { t.points = ""; })).toContain("points: The table is empty.");
    expect(problems((t) => { t.points = t.points.replace("signed_by", "who"); })).toContain("Missing column: signed_by");
    expect(problems((t) => { t.people = '"Ann'; })).toContain("never closed");
  });
  it("refuses what would mislead the plan", () => {
    expect(problems((t) => { t.tests = t.tests.replace("CRAH-*", "CRAK-*"); })).toContain("no point of gate FLINT matches CRAK-*");
    expect(problems((t) => { t.changes = t.changes.replace("2027-01-08", "2027-01-18"); })).toContain("dated after today");
    expect(problems((t) => { t.gates = t.gates.replace("2027-01-13", "2027-01-16"); })).toContain("must be a working day");
    const d = sample();
    d.tests[0].after = ["T02"];
    d.parts[0].behind = "DDC-31";
    d.points.push(d.points[0]);
    expect(check(d)).toEqual(["Point FLINT CRAH-1.SAT is there twice."]);
    d.points.pop();
    expect(check(d).join()).toContain("tests runs in a circle");
    expect(check(d).join()).toContain("path to the screen runs in a circle");
  });
});
