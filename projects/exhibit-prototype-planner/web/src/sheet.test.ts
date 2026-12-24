import { describe, expect, it } from "vitest";
import { sampleProject } from "./sample";
import { partsToSheet, peopleToSheet, readSheets } from "./sheet";

const base = sampleProject();
const parts = partsToSheet(base.parts);
const people = peopleToSheet(base.people);
const cell = (sheet: string, row: number, column: string, value: string) => {
  const rows = sheet.split("\n").map((r) => r.split("\t"));
  rows[row][rows[0].indexOf(column)] = value;
  return rows.map((r) => r.join("\t")).join("\n");
};

describe("pasted sheets", () => {
  it("gives the same project back from its own sheet", () => {
    expect(readSheets(parts, people)).toEqual({ parts: base.parts, people: base.people, errors: [] });
  });
  it("reads commas, quotes and money signs", () => {
    const csv = parts.split("\n").map((r) => r.split("\t").map((c) => `"${c.replace(/"/g, '""')}"`).join(",")).join("\r\n");
    expect(readSheets(csv, people).parts).toEqual(base.parts);
    expect(readSheets(cell(parts, 1, "Cost", "$12,500"), people).parts[0].drawn.cost).toBe(12_500);
  });
  it.each([
    ["Lead days", "soon", "Lead days"],
    ["Lead days", "-3", "Lead days"],
    ["Work days", "900", "Work days"],
    ["Needs", "Moon base", "Moon base"],
  ])("refuses %s = %s and says where", (column, value, word) => {
    const { errors } = readSheets(cell(parts, 1, column, value), people);
    expect(errors[0]).toContain("Parts, row 2");
    expect(errors[0]).toContain(word);
  });
  it("finds parts that wait for each other", () => {
    const sheet = "Part\tNeeds\tWork days\nA\tB\t2\nB\tA\t2";
    expect(readSheets(sheet, people).errors[0]).toMatch(/A.*B.*wait for each other/);
  });
  it("wants the whole test once a question is asked", () => {
    const open = base.parts.findIndex((x) => x.unknown) + 1;
    expect(readSheets(cell(parts, open, "Chance %", ""), people).errors[0]).toContain("Chance %");
    expect(readSheets(cell(parts, open, "Chance %", "140"), people).errors[0]).toContain("Chance %");
  });
  it("reports a missing header, a double name and an impossible date", () => {
    expect(readSheets("Exhibit\tCost\nA\t2", people).errors[0]).toContain("Part");
    expect(readSheets("Part\tWork days\nA\t2\nA\t3", people).errors[0]).toContain("twice");
    expect(readSheets(parts, cell(people, 1, "Free from", "2027-02-30")).errors[0]).toContain("Free from");
    expect(readSheets("", people).errors).toHaveLength(1);
  });
});
