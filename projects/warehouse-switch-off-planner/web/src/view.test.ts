import { describe, expect, it } from "vitest";
import type { Plan, Table, Terms, Total } from "./types";
import { against, csv, date, gap, join, look, scale, scope, size } from "./view";

const total = { off: "2027-05-31", built: "2027-05-03", in_time: true, days: 10, tables: 1, size_gb: 5, jobs: 1, readers: 1, work_cost: 100, new_cost: 50, cost: 150 } as Total;
const table = (name: string, state: Table["fate"]["state"], more: Partial<Table> = {}): Table => ({
  name, size_gb: 5, area: "Sales, west", days: 1, makers: ["load"], feeds: [], log: [],
  fate: { move: state === "moves", readers: state === "moves" ? ["Board"] : [], path: [], ask: [], state, follows: state === "follows" ? ["mart.b", "mart.c"] : [], stopped: [] }, ...more });
const plan = {
  total, everything: total, lost: { "mart.y": ["Finance"] }, tables: [table("mart.a", "moves"), table("mart.b", "waiting"), table("stg.b", "follows")],
  waves: [{ reader: "Board", first: "2027-03-01", last: "2027-03-08", tables: ["mart.a"], jobs: ["load"], both: 0, start: 0, days: 5 }],
  jobs: [{ name: "load", moving: true, constructs: ["cursor", "top"] }, { name: "old", moving: false, constructs: ["cursor"] }],
  constructs: { cursor: 2, top: 0.05 }, window: ["2026-10", "2026-12"], log_short: true, blind: { Analysts: 1 }, blind_jobs: [], empty_months: ["2026-11"], unlisted: [],
} as unknown as Plan;
const terms = { start: "2027-03-01", renewal: "2027-06-03", engineers: 2, license: 640000, compare_weeks: 4, testing: 50, stopped: [] } as unknown as Terms;

describe("dates", () => {
  it("counts days and says before, on and after", () => {
    expect(gap("2027-05-31", "2027-06-03")).toBe(3);
    expect(against(total, "2027-06-03")).toBe("3 days before");
    expect(against(total, "2027-05-31")).toBe("on the day");
    expect(against(total, "2027-05-30")).toBe("1 day after");
    expect(date("2027-05-31")).toBe("May 31, 2027");
  });
  it("keeps a bar inside its box", () => {
    const x = scale("2027-01-01", "2027-01-11");
    expect([x("2027-01-01"), x("2027-01-06"), x("2028-01-01")]).toEqual([0, 50, 100]);
  });
});

describe("words", () => {
  it("joins and sizes", () => {
    expect(join(["a", "b", "c"])).toBe("a, b and c");
    expect([size(0.1), size(1810.3)]).toEqual(["0.1 GB", "1.8 TB"]);
  });
  it("marks a table the short log would lose", () => expect(look(table("mart.y", "waiting"), plan)).toBe("lost"));
});

describe("handover", () => {
  it("quotes commas and disarms formulas", () => {
    const p = { ...plan, tables: [table("=cmd()", "moves"), table("mart.a", "moves")] } as Plan;
    const rows = csv(p).split("\r\n");
    expect(rows[1].startsWith("'=cmd(),\"Sales, west\",5,moves,")).toBe(true);
    expect(rows[2]).toBe('mart.a,"Sales, west",5,moves,1,Board,load');
  });
  it("names what is out, what is rewritten and what is assumed", () => {
    const s = scope(plan, terms);
    expect(s).toContain("mart.b: its owner has not answered");
    expect(s).toContain("stg.b: goes with mart.b and mart.c");
    expect(s).toContain("load: cursor");
    expect(s).not.toContain("old: cursor");
    expect(s).toContain("shorter than a year");
    expect(s).toContain("Analysts builds SQL as it runs");
    expect(s).toContain("empty for Nov 2026");
    expect(s).toContain("not measurements");
  });
  it("does not pass on a table the short log lost, or a stopped reader, as unused", () => {
    const y = table("mart.y", "waiting"), z = table("mart.z", "waiting");
    z.fate.stopped = ["Old report"];
    const s = scope({ ...plan, tables: [y, z] } as Plan, terms);
    expect(s).toContain("mart.y: LEFT OUT BY MISTAKE, Finance needs it");
    expect(s).toContain("mart.z: its owner has not answered, only Old report needs it and that stops");
  });
});
