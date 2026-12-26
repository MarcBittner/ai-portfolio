import { expect, test } from "vitest";
import { SAMPLE } from "./sample";
import { readSite, writeSite } from "./site";

const TINY = `[people]
Staff | Key | Room
Vendor | - | Room; Net
[things]
Key
[ways]
D1 | doors | Front door | Outside | Room | Staff; Vendor | 100 | -
N1 | network | Wall port | Room | Net | anyone | 0 | -
N2 | network | Key server | Net | Key | anyone | 0 | Room
[fixes]
Lock the port | N1 | - | IT | 3 | $1,000 | 0 | 0 | 3.1.1`;

test("reads people, ways and fixes", () => {
  const { site, problems } = readSite(TINY);
  expect(problems).toEqual([]);
  expect(site!.people[1]).toEqual({ name: "Vendor", cleared: [], work: ["Room", "Net"] });
  expect(site!.ways[2]).toMatchObject({ id: "N2", list: "network", who: ["Staff", "Vendor"], needs: ["Room"] });
  expect(site!.fixes[0]).toMatchObject({ closes: ["N1"], keeps: [], days: 3, once: 1000, weekly: 0, seconds: 0 });
});

test("what is written can be read again", () => {
  for (const t of [TINY, SAMPLE]) {
    const a = readSite(t).site!;
    expect(readSite(writeSite(a)).site).toEqual(a);
  }
});

test("each wrong line is named with its number", () => {
  const say = (from: string, to: string) => readSite(TINY.replace(from, to)).problems.join(" ");
  expect(say("Wall port | Room", "Wall port | Rom")).toContain('Line 8: nothing leads to "Rom"');
  expect(say("| N1 | -", "| N9 | -")).toContain('Line 11: there is no way "N9"');
  expect(say("Staff; Vendor", "Staff; Vender")).toContain('Line 7: "Vender" is not in [people]');
  expect(say("| IT | 3 |", "| IT | soon |")).toContain('Line 11: "soon" is not a number of days');
  expect(say("| IT | 3 |", "| IT | -3 |")).toContain("Line 11");
  expect(say("D1 | doors", "D1 | windows")).toContain('Line 7: "windows" must be doors or network');
  expect(say("N2 | network", "N1 | network")).toContain('Line 9: "N1" is used twice');
  expect(say("Staff | Key | Room", "Staff | Kay | Room")).toContain('Line 2: "Kay" is not in [things]');
  expect(readSite("").problems[0]).toContain("[people]");
  expect(readSite("hello").site).toBeNull();
});

test("a long list of groups is read whole, not cut", () => {
  const crew = Array.from({ length: 9 }, (_, i) => `Night crew number ${i + 1}`), t = TINY.replace("Vendor | - | Room; Net", ["Vendor | - | Room; Net", ...crew.map((c) => `${c} | - | -`)].join("\n"));
  const { site, problems } = readSite(t.replace("Outside | Room | Staff; Vendor", `Outside | Room | Staff; Vendor; ${crew.join("; ")}`));
  expect(problems).toEqual([]);
  expect(site!.ways[0].who).toHaveLength(11);
  expect(readSite(writeSite(site!)).site).toEqual(site);
});

test("a name that is too long, a list as a name and a line before the first part are said, not dropped", () => {
  expect(readSite(TINY.replace("Front door", "x".repeat(91))).problems.join(" ")).toContain("Line 7: a name is longer than 90 characters");
  expect(readSite(TINY.replace("Vendor | - |", "Vendor; Guest | - |")).problems.join(" ")).toContain('Line 3: a name cannot contain ";"');
  expect(readSite(`Guest | - | -\n${TINY}`).problems.join(" ")).toContain("Line 1: stands before the first part");
  expect(readSite(TINY.replace("[things]\nKey", "[things]\nKey\nOutside")).problems.join(" ")).toContain('"Outside" is where each route starts');
});
