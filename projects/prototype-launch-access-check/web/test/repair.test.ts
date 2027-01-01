import { expect, it, describe } from "vitest";
import { runCheck } from "../src/engine/run";
import { quickFix, writeRepair } from "../src/engine/repair";
import { SAMPLE_AGREEMENT, SAMPLE_SQL } from "../src/engine/sample";
import type { Agreement } from "../src/engine/types";
import { count, row } from "./read";

const input = { sql: SAMPLE_SQL, agreement: SAMPLE_AGREEMENT, autoGrant: true };

describe("the quick fix", () => {
  it("closes the stranger's door, locks educators out and leaves the view open", async () => {
    const base = await runCheck(input);
    const sql = quickFix(base.schema);
    expect(sql).toContain('alter table public."learners" enable row level security;');
    expect(sql.match(/enable row level security/g)).toHaveLength(1);
    const after = await runCheck({ ...input, repair: sql });
    expect(row(after.report, "learners", "visitor")).toBe("kkkk");
    expect(row(after.report, "learners", "educator")).toBe("XXXX");
    expect(row(after.report, "class_progress", "visitor")).toBe("L");
    expect([count(after.report, "leak"), count(after.report, "lockout")]).toEqual([14, 10]);
  });
});

describe("the written repair", () => {
  it("keeps every promise and leaves the sound table alone", async () => {
    const base = await runCheck(input);
    const repair = writeRepair(base.schema, SAMPLE_AGREEMENT, base.report);
    expect(repair.sql).not.toMatch(/alter table public\."classes"/);
    const after = await runCheck({ ...input, repair: repair.sql });
    expect(after.report.findings).toEqual([]);
    expect(count(after.report, "kept")).toBe(78);
  });

  it("works for a project that grants nothing by itself", async () => {
    const closed = { ...input, autoGrant: false };
    const base = await runCheck(closed);
    expect(count(base.report, "leak")).toBe(0);
    expect(row(base.report, "classes", "educator")).toBe("XXXX");
    const after = await runCheck({ ...closed, repair: writeRepair(base.schema, SAMPLE_AGREEMENT, base.report).sql });
    expect(count(after.report, "kept")).toBe(78);
  });

  it("no longer fits when the agreement changes, and is right again when rewritten", async () => {
    const base = await runCheck(input);
    const old = writeRepair(base.schema, SAMPLE_AGREEMENT, base.report).sql;
    const changed: Agreement = structuredClone(SAMPLE_AGREEMENT);
    changed.rules.learners.scopes.staff.read = "all";
    const stale = await runCheck({ ...input, agreement: changed, repair: old });
    expect(stale.report.findings.map((f) => `${f.kind} ${f.role} ${f.table}`)).toEqual(["lockout staff learners"]);
    const rewrite = async (a: Agreement) => {
      const b = await runCheck({ ...input, agreement: a });
      return (await runCheck({ ...input, agreement: a, repair: writeRepair(b.schema, a, b.report).sql })).report.findings;
    };
    // Staff who may read names also see them through the progress view: no rule can keep both promises.
    const [conflict, ...rest] = await rewrite(changed);
    expect(rest).toEqual([]);
    expect(conflict.id).toBe("leak-staff-class_progress");
    expect([conflict.clash, conflict.why]).toEqual([true, expect.stringMatching(/contradicts itself/)]);
    changed.rules.class_progress.scopes.staff.read = "all";
    expect(await rewrite(changed)).toEqual([]);
  });
});
