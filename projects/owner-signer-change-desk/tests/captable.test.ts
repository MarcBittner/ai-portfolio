import { describe, expect, it } from "vitest";
import { parseCapTable } from "../src/shared/captable";
import { applyEdit } from "../src/shared/edits";
import { traceOwnership } from "../src/shared/ownership";
import { PARTNERS } from "../src/shared/partners";
import { sampleState } from "../src/shared/sample";

const base = sampleState(PARTNERS.harbor).app;

describe("a pasted cap table", () => {
  it("reads commas, tabs, quotes, a header and percent signs, and works out who is a company", () => {
    const text = 'Owner,Owns part of,Percent\n"Elm Capital, Inc.",Larkfield Robotics LLC,50%\nInes Falk\tLarkfield Robotics LLC\t50\nInes Falk,"Elm Capital, Inc.",12.5 %\n';
    const r = parseCapTable(text, base);
    expect(r.errors).toEqual([]);
    expect(r.rows).toEqual([
      { owner: "Elm Capital, Inc.", kind: "company", of: "Larkfield Robotics LLC", bps: 5000 },
      { owner: "Ines Falk", kind: "person", of: "Larkfield Robotics LLC", bps: 5000 },
      { owner: "Ines Falk", kind: "person", of: "Elm Capital, Inc.", bps: 1250 },
    ]);
    const next = applyEdit(base, { kind: "captable", rows: r.rows, was: null });
    // 50 + 50 x 12.5% = 56.25
    expect(traceOwnership(next, 2500).people).toMatchObject([{ name: "Ines Falk", percent: "56.25%" }]);
    expect(next.parties.filter((p) => p.name === "Ines Falk")).toHaveLength(1);
  });
  it("names the line that is wrong", () => {
    const r = parseCapTable("Ines Falk,Larkfield Robotics LLC,abc\nJo,Nowhere Ltd,10\nJust a name\nAl,Larkfield Robotics LLC,120\nAl,Larkfield Robotics LLC,1.234", base);
    expect(r.errors.map((e) => e.slice(0, 7))).toEqual(["Line 1:", "Line 2:", "Line 3:", "Line 4:", "Line 5:"]);
    expect(r.errors[1]).toContain("Nowhere Ltd");
  });
  it("does not take a company with no owners for a person", () => {
    const r = parseCapTable("Pike Ventures LLC,Larkfield Robotics LLC,40\nElm,Larkfield Robotics LLC,30,Listed\nOak Family Trust,Larkfield Robotics LLC,10\nAl Bo,Larkfield Robotics LLC,5\nJo,Larkfield Robotics LLC,5,robot", base);
    expect(r.rows.map((x) => x.kind)).toEqual(["company", "listed", "trust", "person"]);
    expect(r.errors).toEqual(['Line 5: "robot" is not one of person, company, listed, trust.']);
  });
  it("refuses an empty paste", () => expect(parseCapTable(" \n", base).errors).toHaveLength(1));
});
