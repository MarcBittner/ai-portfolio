import { describe, expect, it } from "vitest";
import { sampleBook } from "./book";
import { CHANGES, CURRENT } from "./changes";
import { edgePeople } from "./edges";
import { judge, keepTest, NOTHING } from "./gate";
import { execute } from "./execute";
import { undoRepair } from "./undo";
import type { KeptTest, Scope } from "./types";

const book = sampleBook();
const run = (id: string, over: { code?: string; scope?: Scope; kept?: KeptTest[]; book?: typeof book } = {}) => {
  const change = CHANGES.find((c) => c.id === id)!;
  const b = over.book ?? book;
  const input = { base: CURRENT, code: over.code ?? change.code, book: b, edges: edgePeople(b.plans), own: change.tests, kept: over.kept ?? [] };
  return { change, report: judge(input, execute(input), over.scope ?? change.scope) };
};

describe("today's code", () => {
  it("passes every rule on the sample census and the edge cases", () => {
    const { report } = run("tidy", { code: CURRENT });
    expect(report.oldBreaks).toEqual([]);
    expect(report.verdict).toBe("ship");
    expect(report.counts.changed).toBe(0);
  });
});

describe("the four waiting changes", () => {
  it("every change passes the tests that came with it", () => {
    for (const c of CHANGES) expect([c.id, run(c.id).report.own.every((t) => t.pass)]).toEqual([c.id, true]);
  });
  it("holds the hourly change: people told affordable who are not", () => {
    const { report } = run("hourly");
    expect(report.verdict).toBe("hold");
    expect(new Set(report.newBreaks.map((b) => b.rule))).toEqual(new Set(["affordable"]));
    expect(report.book.filter((r) => r.state === "break").every((r) => r.person.payType === "hourly")).toBe(true);
    expect(report.counts.intended).toBeGreaterThan(0);
  });
  it("ships the hourly change at 130 hours, and still changes people", () => {
    const { report } = run("hourly", { code: CHANGES[0].code.replace("(40 * 52) / 12", "130") });
    expect(report.verdict).toBe("ship");
    expect(report.counts.intended).toBeGreaterThan(0);
  });
  it("holds the age change on the three to one limit, and ships it with a floor at age 21", () => {
    const { change, report } = run("by-age");
    expect(report.verdict).toBe("hold");
    expect(report.newBreaks.every((b) => b.rule === "ratio")).toBe(true);
    const code = change.code.replace("tables.ageCurve[person.age]", "Math.max(1, tables.ageCurve[person.age])");
    expect(run("by-age", { code }).report.verdict).toBe("ship");
  });
  it("holds the tidy-up although nobody on the census moves", () => {
    const { report } = run("tidy");
    expect(report.counts.changed).toBe(0);
    expect(report.verdict).toBe("hold");
    expect(report.newBreaks.every((b) => b.rule === "money")).toBe(true);
  });
  it("ships the 2027 percentage", () => {
    const { report } = run("percent-2027");
    expect(report.verdict).toBe("ship");
    expect(report.counts.intended).toBeGreaterThan(0);
  });
});

describe("scope", () => {
  it("holds a legal change that touches people it did not name", () => {
    const { change } = run("percent-2027");
    const { report } = run("percent-2027", { scope: { ...change.scope, planYear: 2026 } });
    expect(report.newBreaks).toEqual([]);
    expect(report.verdict).toBe("hold");
    expect(report.counts.outside).toBeGreaterThan(0);
  });
  it("does not call a change safe when it does nothing", () => {
    expect(run("hourly", { code: CURRENT }).report.verdict).toBe("unproven");
  });
  it("does not hold an unchanged person against an empty scope", () => {
    expect(run("percent-2027", { scope: { ...NOTHING } }).report.verdict).toBe("hold");
  });
});

describe("harm the author's tests might not cover", () => {
  const at130 = CHANGES[0].code.replace("(40 * 52) / 12", "130");
  const dropped = at130.replace('if (person.payType === "salary") incomes.push(["rate of pay", person.pay]);', "");
  it("holds a change that takes a passing safe harbor away, without help from any test", () => {
    const c = CHANGES[0];
    const input = { base: CURRENT, code: dropped, book, edges: edgePeople(book.plans), own: [], kept: [] };
    const report = judge(input, execute(input), c.scope);
    expect(report.verdict).toBe("hold");
    expect(new Set(report.newBreaks.map((b) => b.rule))).toEqual(new Set(["lost"]));
    const kept = [keepTest(report.newBreaks[0], book, input.edges)];
    expect(run("hourly", { kept, code: dropped }).report.kept[0].pass).toBe(false);
    expect(run("hourly", { kept, code: at130 }).report.kept[0].pass).toBe(true);
  });
  it("holds a change that moves the whole premium onto payroll", () => {
    const code = CURRENT.replace("Math.min(allowance, person.premium)", "0");
    const { report } = run("tidy", { code, scope: { ...NOTHING, areas: ["payroll"] } });
    expect(report.newBreaks.map((b) => b.rule)).toContain("money");
  });
});

describe("kept tests", () => {
  it("a kept person fails the broken code and passes the repaired code", () => {
    const { report } = run("hourly");
    const kept = [keepTest(report.newBreaks[0], book, edgePeople(book.plans))];
    expect(run("hourly", { kept }).report.kept[0].pass).toBe(false);
    expect(run("hourly", { kept, code: CHANGES[0].code.replace("(40 * 52) / 12", "130") }).report.kept[0].pass).toBe(true);
  });
  it("an own test that fails stops the change", () => {
    const { report } = run("hourly", { code: CHANGES[0].code.replace("(40 * 52) / 12", "90") });
    expect(report.counts.intended).toBeGreaterThan(0);
    expect(report.own.some((t) => !t.pass)).toBe(true);
    expect(report.verdict).toBe("hold");
  });
});

describe("code that misbehaves", () => {
  const code = (body: string) => `export function quoteMonth(person, plan, tables) { ${body} }`;
  it("reports a syntax error with its line", () => {
    const { report } = run("hourly", { code: "const a = 1;\nexport function quoteMonth( {" });
    expect(report.verdict).toBe("broken");
    expect(report.headline).toMatch(/line 2/i);
  });
  it("reports a missing function, and an import that is not there", () => {
    expect(run("hourly", { code: "export const x = 1;" }).report.headline).toContain("quoteMonth");
    expect(run("hourly", { code: 'import fs from "fs"; export const quoteMonth = () => fs;' }).report.verdict).toBe("broken");
  });
  it("turns a crash for some people into a named break", () => {
    const crash = CURRENT.replace("const year =", 'if (person.age === 64) throw new Error("no rate for 64");\n  const year =');
    const { report } = run("tidy", { code: crash });
    expect(report.verdict).toBe("hold");
    expect(report.newBreaks[0].message).toContain("no rate for 64");
  });
  it("catches answers that depend on the order people arrive in", () => {
    const sticky = CURRENT.replace("const LATEST = 2026;", "const LATEST = 2026;\nlet seen = 0;").replace("const allowance = selfAllowance", "seen += 1;\n  const allowance = (seen % 2) + selfAllowance");
    expect(run("tidy", { code: sticky }).report.reasons.join(" ")).toMatch(/same person twice/i);
  });
  it("does not let the code edit the census", () => {
    const { report } = run("tidy", { code: code("person.pay = 0; return {};") });
    expect(report.verdict).toBe("hold");
    expect(book.people.every((p) => p.pay > 0)).toBe(true);
  });
});

describe("undoing part of a change", () => {
  const attempt = async (id: string) => {
    const change = CHANGES.find((c) => c.id === id)!;
    return undoRepair(CURRENT, change.code, async (code) => run(id, { code }).report);
  };
  it("keeps the harmless half of the tidy-up", async () => {
    const r = await attempt("tidy");
    expect(r!.report.verdict).toBe("ship");
    expect(r!.code).toContain("planYear(plan)");
    expect(r!.code).toContain("Math.min(allowance, person.premium)");
  });
  it("says so when undoing leaves nothing of the change", async () => {
    expect((await attempt("hourly"))!.report.verdict).toBe("unproven");
  });
});
