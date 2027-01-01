import { beforeAll, describe, expect, it } from "vitest";
import { runCheck, type RunResult } from "../src/engine/run";
import { SAMPLE_AGREEMENT, SAMPLE_SQL } from "../src/engine/sample";
import { count, row } from "./read";

const input = { sql: SAMPLE_SQL, agreement: SAMPLE_AGREEMENT, autoGrant: true };

// Worked out by hand from the SQL and the agreement, before the engine was written.
describe("the sample as built", () => {
  let base: RunResult;
  beforeAll(async () => { base = await runCheck(input); });

  it.each([
    ["learners", "LLLL", "LLLL", "LLLL"], // row level security never switched on
    ["class_progress", "L", "L", "L"], // a view that runs with its owner's rights
    ["quiz_results", "kkkk", "LLkk", "kLkk"], // "authenticated" taken for "owner"
    ["workshop_signups", "LkLL", "LkLL", "kkLk"], // one rule for everything, for everybody
    ["profiles", "kkkk", "kkkk", "XkXk"],
    ["classes", "kkkk", "kkkk", "kkkk"],
    ["lessons", "kkkk", "kkkk", "XXXX"], // staff were forgotten
  ])("%s", (table, visitor, educator, staff) => {
    expect([row(base.report, table, "visitor"), row(base.report, table, "educator"), row(base.report, table, "staff")])
      .toEqual([visitor, educator, staff]);
  });

  it("counts 75 promises and 3 special tries: 27 leaks and 6 locked out", () => {
    expect(base.report.cells).toHaveLength(75);
    expect(base.report.extras.map((e) => [e.table, e.kind, e.status])).toEqual([
      ["learners", "move", "leak"], ["profiles", "locked", "leak"], ["classes", "move", "kept"],
    ]);
    expect([count(base.report, "leak"), count(base.report, "lockout"), count(base.report, "unproven")]).toEqual([27, 6, 0]);
  });

  it("counts the rows a stranger reaches", () => {
    const c = base.report.cells.find((x) => x.table === "learners" && x.role === "visitor" && x.action === "read")!;
    expect([c.leaked, c.outside]).toEqual([8, 8]);
    const q = base.report.cells.find((x) => x.table === "quiz_results" && x.role === "educator" && x.action === "read")!;
    // Priya owns 5 learners and sees Tomas's 3 results; Tomas owns 3 and sees Priya's 5.
    expect([q.leaked, q.outside]).toEqual([8, 8]);
  });

  it("puts the learners' names first and says each fault once", () => {
    expect(base.report.findings.map((f) => `${f.kind} ${f.role} ${f.table} ${f.actions.join("+")}`)).toEqual([
      "leak visitor learners read+add+change+remove",
      "leak visitor workshop_signups read+change+remove",
      "leak visitor class_progress read",
      "leak educator quiz_results read+add",
      "leak educator profiles change",
      "lockout staff lessons read+add+change+remove",
      "lockout staff profiles read+change",
    ]);
  });

  it("names the rule that let the request through", () => {
    const why = (t: string) => base.report.findings.find((f) => f.table === t)!.why;
    expect(why("learners")).toMatch(/row level security/i);
    expect(why("workshop_signups")).toContain("Allow all");
    expect(why("quiz_results")).toContain("Enable read access for authenticated users");
    expect(why("class_progress")).toMatch(/owner's rights/);
  });

  it("shows what came back, not what was expected", () => {
    const e = base.report.findings[0].evidence;
    expect(e.rows[0]).toMatchObject({ first_name: "Ines", support_note: "Reads two grades below level" });
    expect(e.sql).toContain("set local role anon");
  });

  it("follows the self-made staff member to the data it opens", () => {
    const e = base.report.findings.find((f) => f.table === "profiles" && f.kind === "leak")!;
    expect(e.evidence.said).toMatch(/3 of 3 rows in classes/);
  });
});
