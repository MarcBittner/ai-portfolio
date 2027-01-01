import { expect, test } from "vitest";
import { HEADER, parseTrial } from "./csv";

const H = HEADER.join(",");
const line = (school: string, arm: string, id: string, rest = "in,yes,no,0.5,100,50,no") => `${school},North,${arm},${id},${rest}`;
const good = () => {
  const out = [H];
  for (const [s, a] of [["A", "tool"], ["B", "tool"], ["C", "comparison"], ["D", "comparison"]])
    for (let i = 0; i < 3; i++) out.push(line(s, a, `${s}${i}`));
  return out;
};

test("reads a file from a spreadsheet: byte mark, Windows line ends, quotes, other column order", () => {
  const r = parseTrial("\ufeff" + good().join("\r\n").replace("A,North", '"A","North"') + "\r\n");
  expect(r.errors).toEqual([]);
  expect(r.rows).toHaveLength(12);
  expect(r.rows[0]).toMatchObject({ school: "A", tool: true, pretest: 0.5, minutesNamed: 100, learner: false });
});

test.each([
  ["", /empty/],
  ["a,b\n1,2", /Missing columns/],
  [[...good(), line("A", "comparison", "x1")].join("\n"), /both groups/],
  [[...good(), line("A", "tool", "A0")].join("\n"), /twice/],
  [[...good(), line("A", "tool", "x1", "in,yes,no,abc,1,1,no")].join("\n"), /Line 14.*pretest/],
  [[...good(), line("A", "tool", "x1", "in,yes,no,,1,1,no")].join("\n"), /Line 14.*pretest/],
  [[...good(), line("A", "tool", "x1", "in,yes,no,1,-4,1,no")].join("\n"), /minutes/],
  [[...good(), line("A", "tool", "x1", "maybe,yes,no,1,1,1,no")].join("\n"), /school_status/],
  [[...good(), line("A", "tool", "x1", "left,yes,no,1,1,1,no")].join("\n"), /more than one status/],
  [good().slice(0, 7).join("\n"), /at least 2 schools in each group/],
])("says what is wrong with a bad file (%#)", (text, message) => {
  const r = parseTrial(text);
  expect(r.rows).toEqual([]);
  expect(r.errors.join(" ")).toMatch(message);
});
