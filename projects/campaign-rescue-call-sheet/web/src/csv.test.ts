import { describe, expect, it } from "vitest";
import { readCsv, writeCsv } from "./csv";
import { sample } from "./sample";

const base = sample("2027-01-04");
const text = writeCsv(base);
const edit = (line: number, from: string, to: string) => {
  const rows = text.split("\r\n");
  expect(rows[line - 1]).toContain(from);
  rows[line - 1] = rows[line - 1].replace(from, to);
  return readCsv(rows.join("\r\n"), base);
};

describe("a reader's own campaigns", () => {
  it("come back unchanged after a download and a load", () => {
    const { portfolio, errors } = readCsv(text, base);
    expect(errors).toEqual([]);
    expect(portfolio).toEqual(base);
  });
  it("load as a spreadsheet saves or copies them", () => {
    expect(edit(2, "2027-01-29", "1/29/2027").portfolio).toEqual(base);
    const all = text.replaceAll("2027-01-29", "1/29/2027").replaceAll("640000", '"$640,000"');
    expect(readCsv("\ufeff" + all, base).portfolio).toEqual(base);
    expect(readCsv(text.replaceAll(",", "\t").replaceAll('"Low Orbit\t season 2"', "Low Orbit, season 2"), base).portfolio).toEqual(base);
  });
  it("are refused as a whole, with the line and column to fix", () => {
    const bad = edit(2, ",62000,", ",lots,");
    expect(bad.portfolio).toBeNull();
    expect(bad.errors).toEqual(['line 2: money_left must be a number, not "lots"']);
    expect(edit(3, "Creator", "Skywriting").errors[0]).toContain("work must be Paid, Creator, Content or Community");
    expect(edit(2, "62000", "-5").errors[0]).toContain("money_left cannot be below 0");
    expect(edit(3, ",150000,", ",160000,").errors).toEqual(["line 3: target differs from line 2 for the same campaign"]);
    expect(readCsv("a,b\n1,2", base).errors[0]).toContain("missing column");
    expect(readCsv("", base).errors).toEqual(["There is nothing to read."]);
    expect(readCsv(text.replaceAll("2027-01-29", "2027-02-30"), base).errors[0]).toContain("release_date");
  });
  it("must give a pace for a lane that has money, or its cost is unknown", () => {
    expect(edit(2, ",14000,5000,", ",0,0,").errors[0]).toContain("has money left but no weekly spend");
  });
  it("cannot smuggle a formula into the spreadsheet", () => {
    const p = structuredClone(base);
    p.campaigns[0].name = "=HYPERLINK(1)";
    expect(writeCsv(p)).toContain("'=HYPERLINK(1)");
    expect(readCsv(writeCsv(p), base).portfolio!.campaigns[0].name).toBe("=HYPERLINK(1)");
  });
});
