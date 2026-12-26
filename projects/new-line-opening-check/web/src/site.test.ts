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
