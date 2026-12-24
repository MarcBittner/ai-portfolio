import { describe, expect, it } from "vitest";
import type { RunResult } from "../src/app/run.ts";
import { cell, headline, pieces } from "../web/src/view.ts";

const result = (r: Partial<RunResult>): RunResult => ({ outcome: "answered", reasons: [], sql: "", runs: "", changes: [], answer: null, written: null, proof: null, planCost: 1, ...r });
const written = (total: number, foreignTotal: number) => ({ columns: [], rows: [], foreign: [], total, foreignTotal, more: false });

describe("what the screen says", () => {
  it("names the damage", () => {
    expect(headline(result({ written: written(40, 31) }), "A").text).toContain("31 of the 40 rows it would return hold other customers' data");
    expect(headline(result({ written: written(1, 1) }), "A").text).toContain("The one row it would return mixes in other customers' data");
    expect(headline(result({ written: { error: "division by zero", tells: true } }), "A").text).toContain("another customer's row");
    expect(headline(result({ written: { error: "no right to read one of the columns", tells: false } }), "A").text).not.toContain("another customer");
    expect(headline(result({ written: written(4, 0) }), "A").tone).toBe("good");
    expect(headline(result({ outcome: "refused" }), "A").text).toContain("did not run");
  });
  it("shows cents as dollars", () => {
    expect(cell("amount_cents", "1284517")).toBe("$12,845.17");
    expect(cell("returns", "12")).toBe("12");
  });
  it("marks fences, also with brackets inside quoted patterns", () => {
    const fence = "(SELECT regexp_replace(t.a, '[(]?x', E'\\'(') FROM ledger.a AS t OFFSET 0)";
    expect(pieces(`SELECT f(1) FROM ${fence} AS a`)).toEqual([
      { text: "SELECT f(1) FROM ", fence: false }, { text: fence, fence: true }, { text: " AS a", fence: false },
    ]);
  });
});
