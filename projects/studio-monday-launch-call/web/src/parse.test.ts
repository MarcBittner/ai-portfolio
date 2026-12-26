import { expect, test } from "vitest";
import { read, rows } from "./parse.ts";
import type { Texts } from "./parse.ts";
import { SAMPLE } from "./sample.ts";

const swap = (file: keyof Texts, from: string, to: string): Texts => {
  expect(SAMPLE[file]).toContain(from);
  return { ...SAMPLE, [file]: SAMPLE[file].replace(from, to) };
};

test("the sample reads without a fault", () => {
  const { studio, faults } = read(SAMPLE);
  expect(faults).toEqual([]);
  expect(studio!.jobs.length).toBe(7);
  expect(studio!.jobs.filter((j) => !j.signed).length).toBe(1);
});

test("a table copied from a spreadsheet reads the same as CSV", () => {
  const tabs = Object.fromEntries(Object.entries(SAMPLE).map(([k, v]) => [k, v.replaceAll(",", "\t")])) as unknown as Texts;
  expect(read(tabs).studio).toEqual(read(SAMPLE).studio);
});

test("quoted commas and doubled quotes stay in the cell", () => {
  expect(rows('a,b\r\n"x, y","say ""go"""\n\n')).toEqual([{ line: 1, cells: ["a", "b"] }, { line: 2, cells: ["x, y", 'say "go"'] }]);
});

test("each fault names its file, line and column", () => {
  const { studio, faults } = read(swap("tests", ",1,", ",one,"));
  expect(studio).toBeNull();
  expect(faults[0]).toMatchObject({ file: "tests", line: 2 });
  expect(faults[0].text).toContain("round");
});

test("impossible values are refused", () => {
  const bad = (t: Texts) => read(t).faults.map((f) => f.text).join(" | ");
  expect(bad(swap("crew", "Reviewers,", "Lawyers,"))).toMatch(/Lawyers.*Reviewers/s);
  expect(bad(swap("launches", "2027-", "2027-13-"))).toContain("date");
  expect(bad(swap("tests", ",40", ",4"))).toContain("more cases passed than were run");
  expect(bad(swap("launches", ",fixed,", ",maybe,"))).toContain("fixed or movable");
  expect(bad({ ...SAMPLE, launches: "" })).toContain("empty");
  expect(bad({ ...SAMPLE, launches: "a,b\n1,2" })).toContain("column");
});

test("a name used in another table must exist, and a round may appear once", () => {
  const first = SAMPLE.tests.split("\n")[1];
  expect(read({ ...SAMPLE, tests: `${SAMPLE.tests.trim()}\n${first}` }).faults[0].text).toContain("twice");
  expect(read({ ...SAMPLE, tests: `${SAMPLE.tests.trim()}\nNobody,x,1,1,1` }).faults[0].text).toContain("Nobody");
});

test("signed work with no parts is refused, since nothing would be tested", () => {
  expect(read({ ...SAMPLE, parts: SAMPLE.parts.split("\n")[0], tests: SAMPLE.tests.split("\n")[0] }).faults[0].text).toContain("no parts");
});

test("a very long table is refused before it is read", () => {
  expect(read({ ...SAMPLE, tests: "x,".repeat(200_000) }).faults[0].text).toContain("too long");
});

test("a part with fewer than two tests needs the team's estimate, or it would look finished", () => {
  const cut = { ...SAMPLE, tests: SAMPLE.tests.split("\n").filter((l) => !l.startsWith("Osterfield Sport,Layouts")).join("\n") };
  expect(read(cut).faults[0]).toMatchObject({ file: "launches" });
  expect(read(cut).faults[0].text).toContain("planned_rounds");
  expect(read(swap("launches", "5,5,5,4,3,5,3,4,2", "5,5,5,0,3,5,3,4,2")).faults[0].text).toContain("planned_rounds");
});
