import { expect, test } from "vitest";
import { sample } from "./sample";
import { fromText, toText } from "./table";

test("the sample survives a round trip", () => {
  const q = sample();
  expect(fromText(toText(q), q)).toEqual({ quarter: q, errors: [] });
});

test("tab separated cells pasted from a spreadsheet are read", () => {
  const q = sample();
  const t = toText(q);
  t.teams = t.teams.replaceAll(",", "\t");
  expect(fromText(t, q).errors).toEqual([]);
});

test("each bad cell is named with its line, and nothing is loaded", () => {
  const q = sample();
  const t = toText(q);
  const lines = t.teams.split("\n");
  lines[1] = lines[1].replace(/,\d+,/, ",many,");
  t.teams = lines.join("\n");
  const r = fromText(t, q);
  expect(r.quarter).toBeNull();
  expect(r.errors[0]).toMatch(/Teams, line 2: engineers.*many/);
});

const broken: [string, (s: string) => string, RegExp][] = [
  ["unknown team", (s) => s.replace("Life Stages", "Nobody"), /team "Nobody"/],
  ["missing column", (s) => s.replace(",reach", ",rech"), /reach/],
  ["empty", () => "", /empty/i],
  ["negative", (s) => s.replace(/no,\d+,/, "no,-4,"), /-4/],
];
test.each(broken)("launches: %s", (_n, f, re) => {
  const q = sample();
  const t = toText(q);
  t.launches = f(t.launches);
  expect(fromText(t, q).errors.join("\n")).toMatch(re);
});

test("a circle of dependencies is refused", () => {
  const q = sample();
  q.launches[0].needs = q.launches[1].name;
  q.launches[1].needs = q.launches[0].name;
  expect(fromText(toText(q), q).errors.join()).toMatch(/circle/);
});

test("more helped members than members in a beta is refused", () => {
  const q = sample();
  const l = q.launches.find((x) => x.beta)!;
  l.beta!.helped = l.beta!.members + 1;
  expect(fromText(toText(q), q).errors.join()).toMatch(/helped/);
});
