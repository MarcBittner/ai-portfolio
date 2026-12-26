import { describe, expect, it } from "vitest";
import { readTables, writeTables, type Tables } from "./csv";
import { SAMPLE, SETTINGS } from "./sample";

const read = (change: Partial<Tables>) => readTables({ ...SAMPLE, ...change }, SETTINGS);
const errors = (change: Partial<Tables>) => {
  const r = read(change);
  return r.ok ? [] : r.errors.map((e) => `${e.table} ${e.line}: ${e.text}`);
};

describe("reading tables", () => {
  it("reads the sample", () => {
    const r = read({});
    expect(r.ok && [r.data.teams.length, r.data.work.length, r.data.pilots.length]).toEqual([4, 12, 3]);
    expect(r.ok && r.data.work[0]).toMatchObject({ claim: 1800000, needs: "Core database fix", weeks: { Platform: 7, Applications: 22, Payments: 0, "Data and AI": 6 } });
  });

  it("accepts quotes, dollar signs, tabs, Windows line ends and a byte order mark", () => {
    const r = read({
      teams: '\ufeffteam\tengineers\tkeep_running_weeks\r\nPlatform\t5\t14\r\nApplications\t7\t16\r\nPayments\t4\t11\r\nData and AI\t4\t9\r\n',
      work: SAMPLE.work.replace("Instant offers for brokers,CEO,1800000", '"Offers, instant ""now""",CEO,"$1,800,000"'),
    });
    expect(r.ok && r.data.teams[1]).toEqual({ name: "Applications", engineers: 7, runWeeks: 16 });
    expect(r.ok && r.data.work[0]).toMatchObject({ name: 'Offers, instant "now"', claim: 1800000 });
  });

  it("writes what it reads", () => {
    const r = read({ work: SAMPLE.work.replace("Instant offers for brokers,CEO", '"Offers, ""now""",CEO') });
    if (!r.ok) throw new Error();
    expect(readTables(writeTables(r.data), SETTINGS)).toEqual(r);
  });

  it("names the line and the field that is wrong", () => {
    expect(errors({ teams: SAMPLE.teams.replace("Platform,5", "Platform,five") })).toContain('teams 2: engineers: "five" is not a number');
    expect(errors({ teams: SAMPLE.teams.replace("Platform,5", "Platform,-5") })).toContain("teams 2: engineers must be from 0 to 1000");
    expect(errors({ teams: SAMPLE.teams.replace("engineers", "people") })).toContain('teams 1: the column "engineers" is missing');
    expect(errors({ teams: "" })).toContain("teams 1: the table is empty");
    expect(errors({ work: SAMPLE.work.replace("Second bank", '"Second bank') }).join()).toContain("a quote is not closed");
  });

  it("refuses names that point at nothing", () => {
    expect(errors({ incidents: SAMPLE.incidents.replace("locks,Platform,38", "locks,Mobile,38") })).toEqual(['incidents 2: there is no team "Mobile"']);
    expect(errors({ work: SAMPLE.work.replace(",,,Core database fix,,,7", ",,,Magic,,,7") })).toEqual(['work 2: needs "Magic", which is no work and no option group']);
    expect(errors({ pilots: SAMPLE.pilots.replace("AI call assistant for sales", "AI poet") })).toEqual([
      'pilots 3: there is no work called "AI poet"',
      'work 11: evidence is "pilot", but the pilots table has no line for it',
    ]);
  });

  it("does not blame the pilots for a work table it could not read", () => {
    expect(errors({ work: "hello" }).filter((e) => e.startsWith("pilots"))).toEqual([]);
  });

  it("refuses circles, duplicates and an incident that contradicts itself", () => {
    expect(errors({ work: SAMPLE.work.replace("0,60000,1,,Core database fix,,", "0,60000,1,,Core database fix,Instant offers for brokers,") }).join()).toContain("wait for each other");
    expect(errors({ teams: SAMPLE.teams + "Platform,1,1\n" })).toContain('teams 6: "Platform" is there twice');
    expect(errors({ incidents: SAMPLE.incidents.replace("Applications,26,4", "Applications,26,7") })).toEqual(["incidents 3: INC-201 has two different numbers of hours with funding stopped"]);
  });

  it("keeps names that JavaScript objects reserve apart from the data", () => {
    expect(errors({ teams: SAMPLE.teams + "__proto__,1,1\n" })).toContain('teams 6: "__proto__" cannot be used as a name');
  });

  it("holds the size at which the plan can still be searched", () => {
    const more = Array.from({ length: 5 }, (_, i) => `Extra ${i},X,1,finance,0,0,1,,,,,,1,0,0,0`).join("\n");
    expect(errors({ work: SAMPLE.work + more })).toContain("work 1: at most 14 pieces of work, this has 17");
  });
});
