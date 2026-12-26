import { describe, expect, it } from "vitest";
import { applyPatch, change, freshId, list, marks, OWN, readDrafts, undo, type Case } from "./model";

const wide: Case = { id: "wide", name: "W", kind: "attack", story: "", csv: "a\n1", expected: ["1"], limit: false };

describe("draft", () => {
  it("applies a fix and leaves the rest alone", () => {
    const ex = { ...OWN, cases: [wide] };
    const out = applyPatch(ex, { task: "New", case_limit: "wide", add_cases: [{ ...wide, id: "edge" }] });
    expect(out.task).toBe("New");
    expect(out.solution).toBe(OWN.solution);
    expect(out.cases.map((c) => [c.id, c.limit])).toEqual([["wide", true], ["edge", false]]);
    expect(ex.cases[0].limit).toBe(false);
  });
  it("undoes one change at a time", () => {
    const start = { ex: OWN, changes: [], past: [] };
    const two = change(change(start, { ...OWN, task: "1" }, "a"), { ...OWN, task: "2" }, "b");
    expect(undo(two).ex.task).toBe("1");
    expect(undo(undo(two))).toEqual(start);
    expect(undo(start)).toEqual(start);
  });
  it("reads values from lines or commas and finds a free id", () => {
    expect(list(" a, b\n\na ")).toEqual(["a", "b"]);
    expect(freshId({ ...OWN, cases: [{ ...wide, id: "log-1" }] })).toBe("log-2");
  });
  it("reads stored drafts and leaves out damaged ones", () => {
    const good = { ex: OWN, changes: ["a"], past: [{ ex: OWN, changes: [] }] };
    expect(readDrafts(JSON.stringify({ own: good, spray: { ex: { id: "spray" }, changes: [], past: [] } }))).toEqual({ own: good });
    for (const bad of [null, "null", "[1", "3", '{"own":null}', '{"own":{"ex":{}}}']) expect(readDrafts(bad)).toEqual({});
  });
  it("marks only what differs from the model answer", () => {
    const m = marks("HAVING COUNT(*) >= 10", "HAVING COUNT(DISTINCT account) >= 10");
    expect(m.filter((x) => x.fresh).map((x) => x.text)).toEqual(["DISTINCT account"]);
    expect(m.map((x) => x.text).join("")).toBe("HAVING COUNT(DISTINCT account) >= 10");
  });
});
