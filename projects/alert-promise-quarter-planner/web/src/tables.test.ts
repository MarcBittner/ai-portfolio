import { expect, test } from "vitest";
import { SETTINGS, TEAM, WORK, sample } from "./sample";
import { readQuarter, rows } from "./tables";

test("quotes, empty lines and spreadsheet tabs", () => {
  expect(rows("T", 'a,b\n\n"x, ""y""",2\r\n')).toEqual([{ line: 1, cells: ["a", "b"] }, { line: 3, cells: ['x, "y"', "2"] }]);
  const tabs = (t: string) => t.replaceAll(",", "\t");
  expect(readQuarter(tabs(SETTINGS), tabs(WORK), tabs(TEAM))).toEqual(sample());
});

test.each([
  [SETTINGS.replace("second,200", "second,fast"), WORK, TEAM, 'Settings, line 5: "fast"'],
  [SETTINGS.replace("second,200", "second,0"), WORK, TEAM, "must lie between 1 and"],
  [SETTINGS.replace("texts per second,250\n", ""), WORK, TEAM, '"texts per second" is missing'],
  [SETTINGS, WORK.replace("lane=1", "speed=9"), TEAM, 'Work, line 8: "speed" is no known effect'],
  [SETTINGS, WORK.replace("lane=1", "constructor=1"), TEAM, "no known effect"],
  [SETTINGS, WORK.replace("SSO,", "REPLY,"), TEAM, "the id REPLY is there twice"],
  [SETTINGS, WORK.replace("180,yes", "180,maybe"), TEAM, 'signed must be yes or no, not "maybe"'],
  [SETTINGS, WORK, TEAM.replace("Ana,backend", "Ana,magic"), "Team, line 2: skill must be"],
  [SETTINGS, "", TEAM, "Work: the table is empty."],
  [SETTINGS, WORK + '\n"open', TEAM, "a quote is opened"],
])("a faulty cell is named with its place", (s, w, t, says) => {
  expect(() => readQuarter(s, w, t)).toThrow(says);
});
