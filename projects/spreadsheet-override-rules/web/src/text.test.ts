import { describe, expect, it } from "vitest";
import type { Rule, Study, Suggestion } from "./api";
import { headline, isClear, key, open, ruleSheet, show, withLimit } from "./text";

const rule: Rule = { target: "Price", when: [["Rush", "is", "Yes"], ["Cost", "from", 100]], effect: "times", value: 1.15 };
const study = {
  sheet: "Quotes", total: 10, before: 6, right: 8, columns: [{ title: "Price", letter: "C", formula: "=A2*B2" }, { title: "Qty", letter: "A", formula: null }],
  rules: [{ ...rule, words: "When Rush is Yes, Price is 15% higher than the formula", used: 1 }],
  wrong: [{ row: 4, gaps: [{ column: "Price", kept: 173, app: 1733 }] }, { row: 7, gaps: [{ column: "Price", kept: null, app: 5 }] }],
} as unknown as Study;
const suggestion = { breaks: [], against: [], twins: [], gap: null } as unknown as Suggestion;

describe("text", () => {
  it("counts the rows that differ", () => {
    expect(headline(study)).toContain("4 of 10 rows");
    expect(headline({ ...study, before: 10 })).toContain("Nobody typed over");
  });
  it("calls a rule clear only when nothing is left to judge", () => {
    expect(isClear(suggestion)).toBe(true);
    expect(isClear({ ...suggestion, against: [3] })).toBe(false);
    expect(isClear({ ...suggestion, twins: [{ rule, words: "" }] })).toBe(false);
  });
  it("changes the limit and leaves the words alone", () => {
    expect(withLimit(rule, 200).when).toEqual([["Rush", "is", "Yes"], ["Cost", "from", 200]]);
  });
  it("keeps a row open until each of its differences is decided", () => {
    expect(open(study, { [key(4, "Price")]: "mistake" }).map((w) => w.row)).toEqual([7]);
  });
  it("writes the open rows into the rule sheet instead of hiding them", () => {
    const text = ruleSheet(study, { [key(4, "Price")]: "mistake" }, "q.xlsx");
    expect(text).toContain("1. When Rush is Yes, Price is 15% higher than the formula. (1 past row)");
    expect(text).toContain("8 of 10 past rows");
    expect(text).toContain("Row 4, Price: kept 173, app says 1,733. Typing mistake");
    expect(text).toContain("Row 7, Price: kept empty, app says 5. OPEN");
  });
  it("does not list every difference before there is a rule", () => {
    expect(ruleSheet({ ...study, rules: [] }, {}, "q.xlsx")).toContain("2 cells still differ. Add rules first.");
  });
  it("shows small numbers with their decimals", () => {
    expect([show(0.275), show(17338), show(157.05), show(null)]).toEqual(["0.275", "17,338", "157.05", ""]);
  });
});
