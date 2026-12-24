import { describe, expect, it } from "vitest";
import { compileRule } from "../src/rule";
import { SAMPLES } from "../src/samples";
import { parseSchema } from "../src/schema";

const T = "T\n  a number\n  k text\n  to -> T\n";
const problem = (text: string) => {
  try {
    parseSchema(text);
  } catch (e) {
    return (e as Error).message;
  }
  return "";
};

describe("the tables", () => {
  it("puts each formula after what it reads", () => {
    expect(parseSchema(SAMPLES[0]!.schema).order.map((o) => o.column.name)).toEqual(["amount", "spent", "tax"]);
  });
  it("lists who reads a column", () => {
    const s = parseSchema(SAMPLES[0]!.schema);
    expect(s.uses("Orders", "customer")).toEqual([
      { kind: "same row", table: "Orders", column: "amount" },
      { kind: "lookup", table: "Customers", column: "spent", match: "customer", equals: "id" },
    ]);
    expect(s.uses("Customers", "discount")).toEqual([{ kind: "reference", table: "Orders", column: "amount", through: "customer" }]);
  });
  it.each([
    ["", "There is no table yet."],
    ["  a number", "Line 1: a table name at the start"],
    ["T\n  a number\n", "There is no formula yet"],
    [T + "  f = $f + 1", "Line 5: T.f depends on itself."],
    [T + "  f = $g\n  g = $f", "depends on itself."],
    [T + "  f = SUM(T.f WHERE to = $id)", "depends on itself."],
    [T + "  f = $x", 'T has no column named "x"'],
    [T + "  f = $a +", "stops too early"],
    [T + "  f = $k + 1", '"+" needs numbers'],
    [T + "  f = $a > 1", "belongs inside IF"],
    [T + "  f = SUM(T.k WHERE to = $id)", "SUM needs numbers"],
    [T + "  f = SUM(T.a WHERE k = $id)", "They can never match."],
    [T + "  f = SUM(X.a WHERE k = $id)", 'no table named "X"'],
    [T + "  f = SUM(T.a WHERE to = id)", "Write $id"],
    [T + "  f = $a $a", 'left over'],
    [T + "  f = $a # 2", "not something a formula can hold"],
    [T + "  f = AVG($a)", "is not known"],
    [T + "  f = " + "(".repeat(60) + "1" + ")".repeat(60), "too deep"],
    [T + "  f = " + "-".repeat(60) + "1", "too deep"],
    [T + "  __proto__ = 1", "cannot be a column name"],
    [T + "  a number", "two columns named a"],
    [T + "  z -> Nowhere", 'no table named "Nowhere"'],
    [T + "  z date", "is not number, text"],
    ["constructor\n  a number\n  f = $a", ""],
    ["x".repeat(5000), "too long"],
  ])("answers %j with %j", (text, message) => {
    expect(problem(text)).toContain(message);
    if (!message) expect(problem(text)).toBe("");
  });
});

describe("the code of a rule", () => {
  it.each([
    ["export function affected( {", "Line 1 cannot be read"],
    ["const affected = 1", "must export a function named affected"],
    ["import fs from 'fs'; export const affected = () => fs.x", "import types only"],
    ["x.y; export const affected = () => []", "cannot start: x is not defined"],
  ])("refuses %j", (code, message) => {
    expect(() => compileRule(code)).toThrow(message);
  });
});
