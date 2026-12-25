import { describe, expect, it } from "vitest";
import type { Rule, Study, Suggestion } from "./api";
import { explain, headline, isClear, key, open, ruleSheet, show, withLimit } from "./text";

const rule: Rule = { target: "Price", when: [["Rush", "is", "Yes"], ["Cost", "from", 100]], effect: "times", value: 1.15 };
const study = {
  sheet: "Quotes", total: 10, before: 6, right: 8, columns: [{ title: "Price", letter: "C", formula: "=A2*B2" }, { title: "Qty", letter: "A", formula: null }],
  unread: {}, suggestions: [], questions: [],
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
    expect(ruleSheet({ ...study, rules: [], suggestions: [suggestion] }, {}, "q.xlsx")).toContain("2 cells still differ. Add rules first.");
  });
  it("lists the cells when no habit was found at all", () => {
    expect(ruleSheet({ ...study, rules: [] }, {}, "q.xlsx")).toContain("Row 4, Price");
  });
  it("puts unanswered questions and refused suggestions on the sheet people sign", () => {
    const text = ruleSheet({ ...study, questions: [{ words: "Rush is Yes and Ship to is Mexico", target: "Price", first: "8% higher", answers: [] }] }, {}, "q.xlsx", ["When A is B, Price is 1"]);
    expect(text).toContain("OPEN: Rush is Yes and Ship to is Mexico. No past row had both. Price is then 8% higher.");
    expect(text).toContain("not a rule\nWhen A is B, Price is 1.");
  });
  it("tells a value the formula gives from one a rule gives", () => {
    const gap = { column: "Price", kept: 35000, app: 40250 };
    expect(explain(35000, undefined, gap, false)).toBe("Kept: 35,000, as the formula gives. A rule makes the new app say 40,250.");
    expect(explain(35000, undefined, undefined, false)).toBe("Kept: 35,000. That is what the formula gives.");
    expect(explain(7150, 6621, undefined, false)).toContain("A rule in the app explains it.");
    expect(explain(7150, 6621, { ...gap, app: 6621 }, false)).toContain("No rule explains it yet.");
    expect(explain(7150, 6621, { ...gap, app: 7614 }, true)).toBe("Kept: 7,150. The formula gives 6,621. With the rules the new app says 7,614. A person settled it.");
  });
  it("does not call a sheet clean when a column could not be read", () => {
    expect(headline({ ...study, before: 10, unread: { Cost: "x" } })).toContain("in the columns this page can read");
  });
  it("shows small numbers with their decimals", () => {
    expect([show(0.275), show(17338), show(157.05), show(null)]).toEqual(["0.275", "17,338", "157.05", ""]);
  });
});
