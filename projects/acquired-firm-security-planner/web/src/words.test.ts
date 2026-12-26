import { describe, expect, it } from "vitest";
import { bestOrder, reasonFor, run } from "./engine";
import { isDate, planProblems, readList, writeList } from "./list";
import { STEPS, sample } from "./sample";
import { finished, note, seasonWork, why } from "./words";

describe("the pasted list", () => {
  it("reads back what it wrote, quotes and all", () => {
    const firms = sample().firms;
    firms[0].name = 'Harrow, "Slate"';
    expect(readList(writeList(firms), STEPS)).toEqual({ firms, problems: [] });
  });
  it("reads a sheet copied from a spreadsheet and leaves optional columns out", () => {
    const { firms, problems } = readList("Name\tStaff\tClient files\tCloses\r\nOak\t12\t1,200\t2027-01-15\r\n", STEPS);
    expect(problems).toEqual([]);
    expect(firms[0]).toMatchObject({ name: "Oak", staff: 12, files: 1200, freezeFrom: "", done: [] });
  });
  it("names the line and the fault", () => {
    const text = "name,staff,client files,closes,busy from,busy to,connect by,done\nOak,-3,12,2027-02-30,2027-04-01,2027-02-01,soon,mfa vpn\n\nOak,3,1,2027-01-01";
    const { problems } = readList(text, STEPS);
    expect(problems).toHaveLength(2);
    expect(problems[0]).toMatch(/^Line 2, Oak: staff .*closes must be.*ends before it starts.*connect by.*"vpn"/);
    expect(problems[1]).toMatch(/^Line 4, Oak: the name is in the list twice/);
  });
  it("refuses an empty list, a missing header and too many firms", () => {
    expect(readList("  \n", STEPS).problems).toEqual(["The list is empty."]);
    expect(readList("Oak,12", STEPS).problems[0]).toMatch(/Missing: name, staff/);
    expect(readList("name,staff,client files,closes", STEPS).problems).toEqual(["The list has no firm."]);
    expect(readList(["name,staff,client files,closes", ...Array.from({ length: 15 }, (_, i) => `f${i},1,1,2027-01-01`)].join("\n"), STEPS).problems[0]).toMatch(/15 firms/);
  });
  it("knows real dates only", () => expect(["2027-02-28", "2027-02-29", "27-2-1", ""].map(isDate)).toEqual([true, false, false, false]));
  it("finds a plan that cannot be worked out", () => {
    const p = sample();
    expect(planProblems(p)).toEqual([]);
    expect(planProblems({ ...p, hours: [NaN, 1, 1] })).toHaveLength(1);
    expect(planProblems({ ...p, start: "" })).toHaveLength(1);
  });
});

describe("the words", () => {
  const p = sample(), order = bestOrder(p, p.firms.map((f) => f.id)).order, out = run(p, order);
  it("tells why the firm in season cannot be helped with hours", () =>
    expect(why(p, "f6", reasonFor(p, order, "f6"))).toBe("It closes on 15 Feb, inside its own busy season. The steps that touch staff must wait until after 15 Apr, whatever hours you add."));
  it("names what can still be done in the season", () => {
    const work = seasonWork(p, out.firms.find((f) => f.id === "f6")!);
    expect(work.open).toHaveLength(6);
    // Logs may go on in the season but need the sensor, which may not.
    expect(work.during).toEqual(["Separate admin accounts, with MFA"]);
  });
  it("writes a note with the order, the risk to accept and the dates that move", () => {
    const text = note(p, out, 165);
    expect(text).toContain("Quarrystone Tax Group, 8,300 client files, works from 15 Feb to 15 Apr without:");
    expect(text).toContain("Cobalt Ridge CPAs: promised 29 Jan, now 30 Apr");
    expect(text).toContain("no week to spare");
  });
  it("gives the Friday of the week", () => expect(finished(p, 3)).toBe("29 Jan"));
});
