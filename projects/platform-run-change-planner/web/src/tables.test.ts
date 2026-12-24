import { describe, expect, it } from "vitest";
import { cells, readAll, toCsv, withValue } from "./tables";

const people = "Person,Skill,Hours a week,Kind,Rate,Last week\nAnn,Dev,32,employee,95,\nBo,Dev,20,contractor,$150,6\n";
const work = [
  "Code,Name,State,Live week,Must land,Due week,Value a week,Shortest weeks,After,Needs",
  "S1,Old thing,shipped,4,,,,,,",
  'E1,"New, bigger thing",open,,yes,8,"1,200",3,S1,Dev 40',
  "E2,Other,open,,no,9,500,2,E1,Dev 10; Dev 5",
].join("\n");
const log = "Week,Person,Charged to,Ticket,Type,About,Hours\n1,Ann,E1,T-1,Incident,,4.5\n2,Bo,RUN,T-2,build,E1,3\n";
const read = (p = people, w = work, l = log) => readAll({ people: p, work: w, log: l });

it("reads quoted cells, tabs, blank lines and a byte order mark", () => {
  expect(cells('\ufeffa,"b, ""c"""\r\n\r\n1,2\n')).toEqual([[1, ["a", 'b, "c"']], [3, ["1", "2"]]]);
  expect(cells("a\tb\n1\t2,5")).toEqual([[1, ["a", "b"]], [2, ["1", "2,5"]]]);
});

it("reads the three tables", () => {
  const { data, errors } = read();
  expect(errors).toEqual([]);
  expect(data!.people[0].until).toBe(13);
  expect(data!.people[1]).toEqual({ name: "Bo", skill: "Dev", hours: 20, kind: "contractor", rate: 150, until: 6 });
  expect(data!.items[1]).toMatchObject({ code: "E1", name: "New, bigger thing", must: true, due: 8, value: 1200, after: "S1", needs: { Dev: 40 } });
  expect(data!.items[2].needs).toEqual({ Dev: 15 });
  expect(data!.log[0]).toEqual({ week: 1, person: "Ann", charged: "E1", ticket: "T-1", type: "incident", about: "", hours: 4.5 });
});

it("finds columns in any order and by a close name", () => {
  const { data } = read(undefined, undefined, "hours,PERSON,week,charged_to,type\n2,Ann,1,run,incident\n");
  expect(data!.log[0]).toMatchObject({ hours: 2, charged: "RUN", about: "" });
});

describe("says which line is wrong and why", () => {
  const cases: [string, Parameters<typeof read>, RegExp][] = [
    ["empty", ["", work, log], /People: the table is empty/],
    ["only a heading", [people, work, "Week,Person,Charged to,Type,Hours"], /Time log: there is no line under the heading/],
    ["missing column", ["Person,Skill\nAnn,Dev", work, log], /People: the column "Hours a week" is missing/],
    ["bad number", [people.replace("32", "many"), work, log], /People, line 2: "many" in "Hours a week" is not a number/],
    ["too many hours", [people.replace("32", "900"), work, log], /line 2: "Hours a week" must be from 1 to 80/],
    ["not a number at all", [people.replace("32", "1e999"), work, log], /line 2/],
    ["same person twice", [people + "Ann,Dev,3,employee,9,", work, log], /line 4: "Ann" is there twice/],
    ["unknown person", [people, work, log.replace("Bo", "Cy")], /Time log, line 3: "Cy" is not in the People table/],
    ["unknown code", [people, work, log.replace("1,Ann,E1", "1,Ann,E9")], /line 2: "E9" is no code in the Work table/],
    ["negative hours", [people, work, log.replace("4.5", "-4")], /line 2: "Hours" must be from 0 to 80/],
    ["skill nobody has", [people, work.replace("Dev 40", "Data 40"), log], /Work, line 3: nobody in the People table has the skill "Data"/],
    ["needs without hours", [people, work.replace("Dev 40", "Dev"), log], /Work, line 3: "Dev" in "Needs"/],
    ["circle", [people, work.replace("3,S1", "3,E2"), log], /E1 and E2 wait for each other/],
    ["waits for itself", [people, work.replace("3,S1", "3,E1"), log], /E1 waits for itself/],
    ["no open item", [people, work.split("\n").slice(0, 2).join("\n"), log.replace(/E1/g, "S1")], /no open item/],
    ["reserved code", [people, work.replace("S1,Old", "RUN,Old"), log], /"RUN" is kept for run work/],
  ];
  it.each(cases)("%s", (_, args, text) => {
    const r = read(...args);
    expect(r.data).toBeNull();
    expect(r.errors.join("\n")).toMatch(text);
  });
  it("stops listing after some faults", () => {
    const many = "Week,Person,Charged to,Type,Hours\n" + "x,Ann,E1,incident,1\n".repeat(50);
    const { errors } = read(undefined, undefined, many);
    expect(errors).toHaveLength(9);
    expect(errors[8]).toMatch(/42 more/);
  });
  it("refuses a table that is too long", () => {
    expect(read(undefined, undefined, log + "1,Ann,E1,,incident,,1\n".repeat(6000)).errors.join()).toMatch(/at most 5000 lines/);
  });
});

it("is not confused by names that every object has", () => {
  const r = read(people.replace(/Dev/g, "constructor"), work.replace(/Dev/g, "constructor"), log.replace("Incident", "toString"));
  expect(r.data!.items[1].needs).toEqual({ constructor: 40 });
});

it("writes cells that a spreadsheet cannot run as a formula", () => {
  expect(toCsv([["a", 'say "x", y'], ["=1+1", -2]])).toBe('a,"say ""x"", y"\r\n\'=1+1,-2\r\n');
});

it("changes one value and leaves the rest of the table readable", () => {
  const next = withValue(work.replace("shipped,4", "shipped,-3"), "E2", 750);
  const { data, errors } = read(undefined, next);
  expect(errors).toEqual([]);
  expect(data!.items.map((i) => i.value)).toEqual([0, 1200, 750]);
  expect(data!.items[0].live).toBe(-3);
});

it("refuses a log that does not start in week 1, because the empty weeks would count as quiet ones", () => {
  expect(read(undefined, undefined, log.replace("1,Ann", "14,Ann").replace("2,Bo", "15,Bo")).errors.join()).toMatch(/Time log: the first week is 14/);
});
