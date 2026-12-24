import { describe, expect, it } from "vitest";
import { parseClaims, parseLog, toCsv, crossCheck } from "./parse";

const HEAD = "task,person,week,items,minutes,returned,ai_items\n";
const CHEAD = "task,team,claim,hours,start_week,connector\n";

describe("reading a pasted table", () => {
  it("reads commas, semicolons, tabs and quotes", () => {
    const want = { task: "Letters, short", person: "p1", week: 2, items: 10, minutes: 95.5, returned: 1, ai: 4 };
    expect(parseLog(HEAD + '"Letters, short",p1,2,10,95.5,1,4').rows).toEqual([want]);
    for (const d of [";", "\t"]) {
      const text = HEAD.replaceAll(",", d) + ["Letters, short", "p1", 2, 10, 95.5, 1, 4].join(d) + "\r\n\r\n";
      expect(parseLog(text).rows).toEqual([want]);
    }
  });

  it("finds columns by name in any order and ignores others", () => {
    const r = parseLog("Week,Person,Task,AI items,Returned,Minutes,Items,Site\n1,p,A,0,0,50,5,North");
    expect(r.errors).toEqual([]);
    expect(r.rows[0].minutes).toBe(50);
  });

  it("names the line and the reason", () => {
    const r = parseLog(HEAD + "A,p1,1,10,90,0,0\nA,p1,1,10,90,0,0\nA,p2,1,10,x,0,0\nA,p3,1,5,50,6,0\nA,p4,1,5,50,0,9\nA,p5,1.5,5,50,0,0\nA,p6,1,-1,50,0,0");
    expect(r.errors.map((e) => e.match(/^Line (\d+)/)![1])).toEqual(["3", "4", "5", "6", "7", "8"]);
    expect(r.errors[0]).toContain("twice");
    expect(r.errors[1]).toContain("minutes");
  });

  it("refuses calendar week codes, whose gaps are not weeks", () => {
    expect(parseLog(HEAD + "A,p1,202601,10,90,0,0").errors[0]).toContain("count up from 1");
  });

  it("says which column is missing and refuses an empty box", () => {
    expect(parseLog("task,person\nA,p").errors[0]).toContain("week");
    expect(parseLog("  ").errors[0]).toContain("empty");
    expect(parseClaims(CHEAD).errors[0]).toContain("no rows");
  });

  it("refuses a table that is too long", () => {
    const text = HEAD + Array.from({ length: 20001 }, (_, i) => `A,p${i},1,1,1,0,0`).join("\n");
    expect(parseLog(text).errors[0]).toContain("20,000");
  });

  it("reads claims and checks that rows of one task agree", () => {
    const ok = parseClaims(CHEAD + "A,Ops,Skill,40,5,approved\nA,Ops,Class,20,5,approved");
    expect(ok.rows).toHaveLength(2);
    expect(parseClaims(CHEAD + "A,Ops,Skill,40,5,approved\nA,Ops,Class,20,6,approved").errors[0]).toContain("start week");
    expect(parseClaims(CHEAD + "A,Ops,Skill,40,5,maybe").errors[0]).toContain("connector");
  });

  it("spots names that do not match between the two tables", () => {
    const { rows: claims } = parseClaims(CHEAD + "A,Ops,Skill,40,5,none");
    const { rows } = parseLog(HEAD + "a,p1,1,10,90,0,0");
    expect(crossCheck(claims, rows)).toHaveLength(2);
  });

  it("gives back what it read", () => {
    const { rows } = parseLog(HEAD + '"A ""x"", y",p1,1,10,90,0,0');
    expect(parseLog(toCsv(rows)).rows).toEqual(rows);
  });

  it("disarms cells a spreadsheet would run", () => {
    const { rows } = parseLog(HEAD + "=1+1,p1,1,10,90,0,0");
    expect(toCsv(rows)).toContain("'=1+1");
  });
});
