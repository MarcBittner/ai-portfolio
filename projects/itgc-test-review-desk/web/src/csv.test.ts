import { expect, it } from "vitest";
import { parseTable } from "./csv";

const cols = [{ name: "id" }, { name: "left_on", date: true }];

it("reads commas, tabs from a spreadsheet, quotes, a byte order mark and Windows line ends", () => {
  expect(parseTable("\uFEFFID,Left On\r\n\"a,1\",2026-03-02\r\n\r\n", cols, "List").rows).toEqual([{ id: "a,1", left_on: "2026-03-02" }]);
  expect(parseTable("id\tleft_on\tteam\nx\t2026-03-02\tops", cols, "List").rows[0].id).toBe("x");
});
it("names the line of a date it will not guess at", () => {
  expect(parseTable("id,left_on\na,03/04/2026", cols, "List").errors[0]).toMatch(/List, line 2.*03\/04\/2026.*YYYY-MM-DD/);
  expect(parseTable("id,left_on\na,2026-02-30", cols, "List").errors).toHaveLength(1);
});
it("counts lines correctly past blank lines and quoted line breaks", () => {
  expect(parseTable("id,left_on\n\n\"a\nb\",2026-01-02\nc,soon", cols, "List").errors[0]).toContain("line 5");
});
it("reports a missing column, a missing key and an unclosed quote", () => {
  expect(parseTable("id,when\na,2026-01-01", cols, "List").errors[0]).toContain("left_on");
  expect(parseTable("id,left_on\n,2026-01-01", cols, "List").errors[0]).toContain("line 2");
  expect(parseTable("id,left_on\n\"a,2026-01-01", cols, "List").errors[0]).toContain("quote");
  expect(parseTable("", cols, "List").errors[0]).toContain("empty");
});

it("refuses a line with more cells than the first line, which a comma in a note causes", () => {
  const cols = [{ name: "id" }, { name: "note" }];
  expect(parseTable("id,note\nA,late, but fine", cols, "Sheet").errors[0]).toMatch(/line 2.*quotes/);
  expect(parseTable('id,note\nA,"late, but fine",,', cols, "Sheet").errors).toEqual([]);
});
