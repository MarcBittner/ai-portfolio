import { describe, expect, it } from "vitest";
import type { Overview, Report, Row, Run } from "./types";
import { atStart, customers, groups, headline, pieces, shortBuild, worstRun } from "./view";

const row = (id: string, verdict: string) => ({ id, verdict }) as Row;
const run = (facts: Record<string, string>, verdict: string) => ({ facts, verdict }) as unknown as Run;

describe("the report", () => {
  it("lists the worst verdict first and leaves out empty groups", () => {
    expect(groups([row("a", "works"), row("b", "new-route"), row("c", "wrong-result")]).map((g) => g.verdict))
      .toEqual(["wrong-result", "new-route", "works"]);
  });
  it("fills the line above the list from the run", () => {
    const summary = { answers: 5, wrong: 1, wrong_passed_by_words: 1, need_attention: 3, need_attention_passed_by_words: 2 };
    expect(headline({ summary, elapsed_ms: 12.4 } as Report)).toBe("5 answers carried out in 12 ms. 1 ends in the wrong " +
      "place. Comparing the words alone would have passed 1 of 1, and 2 of all 3 that need attention.");
  });
  it("shortens only a build that ends in zero", () => {
    expect([shortBuild("8.4.0"), shortBuild("8.4.1")]).toEqual(["8.4", "8.4.1"]);
  });
});

describe("the tour", () => {
  const o = { current: "8.4.0", approved_repairs: 0, waiting: [] } as unknown as Overview;
  it("starts only on data that nobody has changed", () => {
    expect([o, { ...o, current: "8.4.1" }, { ...o, approved_repairs: 1 }, { ...o, waiting: [{}] } as Overview]
      .map((x) => atStart(x, "8.4.0"))).toEqual([true, false, false, false]);
  });
});

describe("one answer", () => {
  const runs = [run({ plan: "monthly", sim: "eSIM" }, "works"), run({ plan: "monthly", sim: "plastic" }, "works"),
    run({ plan: "prepaid", sim: "eSIM" }, "not-possible")];
  it("opens on the customer for whom it does worst", () => expect(worstRun(runs)).toBe(2));
  it("offers one choice for each customer the verdict tells apart", () => {
    expect(customers({ depends_on: ["plan"], runs })).toEqual([
      { label: "plan: monthly", index: 0 }, { label: "plan: prepaid", index: 2 }]);
  });
  it("finds the control names in a step", () => {
    expect(pieces("Tap **Pause**.")).toEqual([
      { text: "Tap ", bold: false }, { text: "Pause", bold: true }, { text: ".", bold: false }]);
  });
});
