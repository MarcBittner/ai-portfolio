import { describe, expect, it } from "vitest";
import { loadDb } from "../src/engine/data";
import { parse } from "../src/engine/lang";
import { prove } from "../src/engine/proof";
import { findFix } from "../src/engine/repair";
import { runWorkflow } from "../src/engine/workflow";
import { SAMPLE_CSVS, SAMPLE_DATE, SCENARIOS, type Case } from "../src/engine/samples";

const db = loadDb(SAMPLE_CSVS).db!;
const [course, devices, approvals] = SCENARIOS;
const proof = (q: string, cases: Case[]) => prove(parse(q), db, SAMPLE_DATE, cases);
const listed = (q: string) => proof(q, []).people.filter((p) => p.listed).map((p) => p.id);
const yes = (id: string): Case => ({ personId: id, expect: true, why: "answered" });
const no = (id: string): Case => ({ personId: id, expect: false, why: "answered" });

// Worked out by hand from the sample tables, for 2 March 2026 (180 days back is 3 September 2025).
const COURSE_RIGHT = `SELECT name FROM employees WHERE status = 'ACTIVE'
  AND EXISTS(reports WHERE work_state = 'CA' AND status = 'ACTIVE')
  AND COALESCE(manager_since, start_date) < TODAY - 180
  AND NOT EXISTS(trainings WHERE course = 'Supervisor conduct' AND completed_on IS NOT NULL)`;

describe("overdue supervisor course", () => {
  it("first query: two missed, one wrongly listed, one listed twice, one open question", () => {
    const p = proof(course.query, course.cases);
    expect(listed(course.query)).toEqual(["E02", "E05"]);
    expect(p.cases.filter((c) => !c.pass).map((c) => c.personId)).toEqual(["E03", "E09", "E05"]);
    expect(p.repeated.map((r) => [r.id, r.rows])).toEqual([["E02", 2]]);
    expect(p.open.map((r) => r.id)).toEqual(["E04"]);
    expect(p.open[0].blanks).toEqual(["manager_since"]);
  });
  it("the right query lists exactly four people", () => {
    expect(listed(COURSE_RIGHT)).toEqual(["E02", "E03", "E04", "E09"]);
    const p = proof(COURSE_RIGHT, [...course.cases, yes("E04")]);
    expect(p.cases.every((c) => c.pass)).toBe(true);
    expect([p.open.length, p.repeated.length]).toEqual([0, 0]);
  });
  it("finds four edits that pass, once the question is answered", () => {
    const cases = [...course.cases, yes("E04")];
    const fix = findFix(parse(course.query), db, SAMPLE_DATE, cases);
    expect(fix.passes).toBe(true);
    expect(fix.edits).toHaveLength(4);
    expect(listed(fix.query)).toEqual(["E02", "E03", "E04", "E09"]);
  });
  it("finds three edits when the answer is no", () => {
    const fix = findFix(parse(course.query), db, SAMPLE_DATE, [...course.cases, no("E04")]);
    expect(fix.passes).toBe(true);
    expect(fix.edits).toHaveLength(3);
    expect(listed(fix.query)).toEqual(["E02", "E03", "E09"]);
  });
  it("names a condition that no case tests", () => {
    const p = proof(COURSE_RIGHT, [...course.cases.filter((c) => c.personId !== "E08"), yes("E04")]);
    expect(p.untested.map((u) => [u.text, u.example])).toEqual([["status = 'ACTIVE'", "E08"]]);
  });
});

describe("devices not returned", () => {
  it("first query wrongly lists the intern who never had a device", () => {
    const p = proof(devices.query, devices.cases);
    expect(p.cases.filter((c) => !c.pass).map((c) => c.personId)).toEqual(["E30"]);
    expect(p.repeated.map((r) => r.id)).toEqual(["E29"]);
    expect(p.open.map((r) => r.id)).toEqual(["E31"]);
  });
  it("is fixed with two edits", () => {
    const fix = findFix(parse(devices.query), db, SAMPLE_DATE, [...devices.cases, yes("E31")]);
    expect(fix.edits).toHaveLength(2);
    expect(listed(fix.query)).toEqual(["E29", "E31", "E33"]);
  });
});

describe("approver is gone", () => {
  it("asks about the new hire with no manager", () => {
    const p = proof(approvals.query, approvals.cases);
    expect(p.cases.every((c) => c.pass)).toBe(true);
    expect(p.open.map((r) => r.id)).toEqual(["E36"]);
  });
  it("needs an exception for the chief executive, and says it rests on one person", () => {
    const fix = findFix(parse(approvals.query), db, SAMPLE_DATE, [...approvals.cases, yes("E36")]);
    expect(fix.passes).toBe(true);
    expect(listed(fix.query)).toEqual(["E23", "E35", "E36"]);
    expect(fix.edits.some((e) => e.exception)).toBe(true);
  });
});

it("says so when no set of edits passes", () => {
  const fix = findFix(parse("SELECT name FROM employees WHERE status = 'LEAVE'"), db, SAMPLE_DATE, [yes("E14"), no("E15")]);
  expect(fix.passes).toBe(false);
  expect(fix.stillWrong).toContain("E14");
});

it("warns about a value that is nowhere in the data", () => {
  const p = proof("SELECT name FROM employees WHERE work_state = 'California'", []);
  expect(p.notes[0]).toContain("California");
  expect(p.notes[0]).toContain("CA");
});

// Days on the list, 2 to 31 March: Dana 7 (finishes on the 9th), Omar, Priya and Ken 30 each,
// Tomas 29 (late from the 3rd), Aisha 16 (back on the 16th), Ruth 12 (Tess's address arrives on the 20th).
describe("30-day run", () => {
  const q = parse(COURSE_RIGHT);
  it("every day: 154 calls where 7 were needed, and Dana's hold is never lifted", () => {
    const r = runWorkflow(q, db, SAMPLE_DATE, "every-day");
    expect(r.calls).toHaveLength(154);
    expect(r.needless).toBe(147);
    expect(r.stuck).toEqual([{ id: "E02", from: "2026-03-09", days: 23 }]);
  });
  it("on joining: 7 calls, Dana still stuck", () => {
    const r = runWorkflow(q, db, SAMPLE_DATE, "on-join");
    expect([r.calls.length, r.needless, r.stuck.length]).toEqual([7, 0, 1]);
  });
  it("on joining, undone on leaving: 8 calls, nothing stuck", () => {
    const r = runWorkflow(q, db, SAMPLE_DATE, "on-join-undo");
    expect([r.calls.length, r.needless, r.stuck.length]).toEqual([8, 0, 0]);
    expect(r.calls.find((c) => c.kind === "undo")).toMatchObject({ id: "E02", date: "2026-03-09" });
  });
  it("a person listed twice gets the action twice", () => {
    const r = runWorkflow(parse(course.query), db, SAMPLE_DATE, "on-join");
    expect(r.calls.filter((c) => c.id === "E02")).toHaveLength(2);
    expect(r.needless).toBe(r.calls.length - new Set(r.calls.map((c) => c.id)).size);
  });
});
