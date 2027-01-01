import { expect, it } from "vitest";
import { loadDb } from "../src/engine/data";
import { parse } from "../src/engine/lang";
import { prove } from "../src/engine/proof";
import { findFix } from "../src/engine/repair";
import { SAMPLE_CSVS, SAMPLE_DATE, SCENARIOS, type Case } from "../src/engine/samples";

// Expected lists checked against SQLite with the same four people.
const db = loadDb({
  ...SAMPLE_CSVS,
  employees: "id,name,status,work_state,manager_id\n1,Ann,ACTIVE,CA,\n2,Bo,ACTIVE,,1\n3,Cy,ACTIVE,NY,1\n4,Di,LEAVE,CA,2",
  trainings: "id,employee_id,course\nT1,1,CA\nT2,1,NY",
  changes: "date,table,id,field,value",
}).db!;
const people = (q: string) => prove(parse(q), db, SAMPLE_DATE, []).people;
const listed = (q: string) => people(q).filter((p) => p.listed).map((p) => p.name);

it("drops a person when NOT IN meets a blank in its list, as SQL does, and asks about them", () => {
  const q = "SELECT name FROM employees WHERE status NOT IN ('GONE', work_state)";
  expect(listed(q)).toEqual(["Ann", "Cy", "Di"]);
  expect(people(q).filter((p) => p.unsure).map((p) => p.name)).toEqual(["Bo"]);
});

it("joins a list that is only named inside IN", () => {
  expect(listed("SELECT name FROM employees WHERE work_state IN ('TX', trainings.course)")).toEqual(["Ann"]);
});

const sample = loadDb(SAMPLE_CSVS).db!;
it.each([
  "SELECT name FROM employees WHERE devices.kind IN ('Phone', devices.serial)",
  "SELECT name FROM employees WHERE NOT EXISTS(trainings WHERE completed_on IS NULL) OR devices.serial LIKE 'S%'",
  "SELECT name FROM employees WHERE COUNT(trainings WHERE completed_on IS NULL) = 0 OR devices.serial LIKE 'S%'",
])("searches for a fix without failing: %s", (q) => {
  const fix = findFix(parse(q), sample, SAMPLE_DATE, SCENARIOS[1].cases);
  expect(() => prove(parse(fix.query), sample, SAMPLE_DATE, [])).not.toThrow();
});

it("names the people still listed twice when no fix is found", () => {
  const cases: Case[] = [{ personId: "E08", expect: true, why: "" }, { personId: "E20", expect: false, why: "" }];
  const fix = findFix(parse("SELECT name FROM employees WHERE reports.work_state = 'CA' OR status = 'LEAVE'"), sample, SAMPLE_DATE, cases);
  expect(fix.passes).toBe(false);
  expect(fix.stillWrong).toEqual([]);
  expect(fix.stillTwice).toContain("E02");
});
