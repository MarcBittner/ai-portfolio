import { expect, it } from "vitest";
import { parseTables, readsCsv, streamsCsv } from "./parse";
import { READS, STREAMS } from "./sample";

const S = "partner,letter,language,stakes,letters_per_week,read_minutes,hand_minutes,fixed_percent,template_hours,version,sent_unread\n";
const R = "partner,letter,language,date,version,qualified,letters_read,serious_errors,reviewer,note\n";
const row = "City,Notice,Arabic,rights,50,5,20,0,0,v1,0";

it("the sample survives a round trip through its own table", () => {
  const r = parseTables(streamsCsv(STREAMS), readsCsv(READS));
  expect(r.errors).toEqual([]);
  expect(r.streams).toEqual(STREAMS);
  expect(r.reads).toEqual(READS);
});
it("takes tabs, quotes, any column order and Windows line ends", () => {
  const r = parseTables(`letter\tpartner\tlanguage\tstakes\tletters_per_week\tread_minutes\thand_minutes\tversion\r\n"Notice, short"\tCity\tArabic\tAction\t50\t5\t20\tv1\r\n`, "");
  expect(r.errors).toEqual([]);
  expect(r.streams[0]).toMatchObject({ letter: "Notice, short", stakes: "action", fixed: 0, unread: 0 });
});
it.each([
  ["", "", "Letters: paste a table"],
  ["a,b\n1,2", "", "Letters: the column partner is missing"],
  [S + "City,Notice,Arabic,high,50,5,20,0,0,v1,0", "", "Letters, line 2: stakes must be rights, action or information"],
  [S + "City,Notice,Arabic,rights,-5,5,20,0,0,v1,0", "", "Letters, line 2: letters_per_week must be a number from 1 to 1,000,000"],
  [S + row + "\n" + row, "", "Letters, line 3: this letter is listed twice"],
  [S + row, R + "City,Other,Arabic,2027-01-01,v1,yes,5,0,A,", "Reads, line 2: there is no such letter in the first table"],
  [S + row, R + "City,Notice,Arabic,2027-01-01,v1,yes,5,6,A,", "Reads, line 2: more serious errors than letters"],
  [S + row, R + "City,Notice,Arabic,2027-01-01,v1,maybe,5,0,A,", "Reads, line 2: qualified must be yes or no"],
  [S + row, R + "City,Notice,Arabic,01/02/2027,v1,yes,5,0,A,", "Reads, line 2: date must look like 2027-02-01"],
])("%j names the fault", (s, r, message) => expect(parseTables(s, r).errors[0]).toContain(message));
it("a broken first table is not blamed on the reads", () => {
  expect(parseTables("a,b\n1,2", readsCsv(READS)).errors).toHaveLength(1);
});
