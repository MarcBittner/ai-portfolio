import { describe, expect, it } from "vitest";
import { runChecks } from "../src/shared/checks.js";
import { evaluate } from "../src/shared/sheet.js";
import { TASKS } from "../src/shared/tasks.js";

const where = (id: string) => runChecks(TASKS.find((t) => t.id === id)!).map((f) => `${f.where}:${f.criterion}`);

describe("formulas", () => {
  const grid = [[2, 4, "=A1+B1"], ["=C1*2", "=A3", 0]];
  it("evaluates references, ranges and precedence", () => {
    expect(evaluate(grid, "=SUM(A1:C1)+A2/2*3")).toBe(30);
    expect(evaluate(grid, "=AVERAGE(A1:B1)-(1+1)")).toBe(1);
  });
  it("rejects loops, division by zero and junk", () => {
    expect(() => evaluate([["=B1", "=A1"]], "=A1")).toThrow(/circular/);
    expect(() => evaluate(grid, "=1/C2")).toThrow(/zero/);
    expect(() => evaluate(grid, "=1+")).toThrow();
    expect(() => evaluate(grid, "=process.exit()")).toThrow();
  });
});

describe("automatic checks", () => {
  it("finds the planted spreadsheet errors and passes the right cells", () => {
    expect(where("sales-sheet")).toEqual([
      "D4:accuracy",
      "D5:usability",
      "B6:accuracy",
      "D6:accuracy",
    ]);
  });
  it("finds the invented figure, missing section and length in the memo", () => {
    expect(where("survey-memo")).toEqual(["paragraph 2:accuracy", "whole answer:quality", "whole answer:usability"]);
  });
  it("finds the wrong figure and the crowded slide", () => {
    expect(where("pilot-deck")).toEqual(["slide 2:accuracy", "slide 2:usability"]);
  });
});
