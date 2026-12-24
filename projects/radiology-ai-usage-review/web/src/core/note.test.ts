import { describe, expect, it } from "vitest";
import { check, type Facts, template } from "./note";

const facts: Facts = {
  used: "45.0%", usedCount: 90, eligible: 200, target: "70.0%", period: "2 November 2026 to 29 November 2026",
  review: "28 January 2027", reaches: true, projected: "90.0%", firstPass: null, sooner: null, soonerPeriod: null,
  asks: [
    { owner: "Trust PACS team", ask: 'Add "XR Chest mobile" to the AI routing rule', by: "14 December 2026" },
    { owner: "Trust PACS team", ask: "Give reader T1 access to AI results", by: "7 December 2026" },
  ],
};

describe("checking the note", () => {
  it("passes its own template, whatever the outcome", () => {
    expect(check(template(facts), facts)).toEqual([]);
    for (const f of [{ ...facts, reaches: false, firstPass: "1 February 2027" }, { ...facts, asks: [] },
      { ...facts, sooner: "38%", soonerPeriod: "21 September 2026 to 29 November 2026" }, { ...facts, reaches: false }]) expect(check(template(f), f)).toEqual([]);
  });

  it("catches a number that is not in the facts", () => {
    expect(check(template(facts) + " Use rose by 12%.", facts)).toEqual(["12% is not a figure from this log"]);
  });

  it("refuses the sentence the README asks the reader to add", () => {
    expect(check(template(facts) + " Reports are 30% faster.", facts)).toEqual([
      "30% is not a figure from this log", '"faster" claims speed; that did not hold like for like']);
  });

  it("catches a missing headline figure and a missing date", () => {
    expect(check("All fine.", facts)).toEqual([
      "Leaves out the measured use, 45.0%", "Leaves out the date 14 December 2026", "Leaves out the date 7 December 2026"]);
  });

  it("catches clinical claims the log cannot support", () => {
    expect(check(template(facts) + " The AI caught missed cancers.", facts).join()).toMatch(/clinical benefit/);
  });

  it("allows 'sooner' only when the like-for-like test held", () => {
    const line = " Flagged studies were reported sooner.";
    expect(check(template(facts) + line, facts).join()).toMatch(/like for like/);
    expect(check(template({ ...facts, sooner: "38%", soonerPeriod: "21 September 2026 to 29 November 2026" }) + line, { ...facts, sooner: "38%", soonerPeriod: "21 September 2026 to 29 November 2026" })).toEqual([]);
  });

  it("will not let a plan that falls short sound like a promise", () => {
    const f = { ...facts, reaches: false };
    expect(check(template(f) + " We will reach the target.", f).join()).toMatch(/promise/);
  });

  it("catches right figures in the wrong place", () => {
    const swapped = template(facts).replace("(45.0%)", "(70.0%)").replace("level is 70.0%", "level is 45.0%");
    const said = check(swapped, facts).join();
    expect(said).toMatch(/90 studies is 45.0%/);
    expect(said).toMatch(/45.0% is given as the agreed level/);
    expect(check(template(facts).replace("is 90.0%", "is 70.0%"), facts).join()).toMatch(/70.0% is given as the estimate/);
  });

  it.each(["Three hundred more X-rays.", "Eighty more a week.", "A quarter of studies."])("catches a figure in words: %s", (line) => {
    expect(check(`${template(facts)} ${line}`, facts).join()).toMatch(/figure in words/);
  });

  it("says which period the speed figure covers", () => {
    const f = { ...facts, sooner: "38%", soonerPeriod: "21 September 2026 to 29 November 2026" };
    expect(template(f)).toContain("21 September 2026");
  });
});
