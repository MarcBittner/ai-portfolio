import { describe, expect, it } from "vitest";
import { countLine, dayName, leftOutLine, restsOn, type Counts, type Promised } from "./lib";

describe("the lines the page builds", () => {
  it("counts what was left out, and says so when nothing was", () => {
    expect(leftOutLine(1)).toBe("1 left out: nobody promised it");
    expect(leftOutLine(0)).toBe("Nothing left out");
  });

  it("names every number of the count from the run", () => {
    const counts = {
      pairs: 3, real: 9, unsupported_shown: ["x"], missed: ["a", "b"], left_out: 5, left_out_quote_stands: 4,
    } as unknown as Counts;
    expect(countLine(counts)).toContain("1 thing shown that nobody promised, 2 of 9 real promises missed");
    expect(countLine(counts)).toContain("4 of 5 left out");
  });

  it("shows no date instead of guessing one", () => {
    expect(dayName(null)).toBe("no date");
    expect(dayName("2027-01-08")).toBe("January 8");
  });

  it("keeps both sentences of a moved promise", () => {
    const p = { history: [{ proofs: [{ turn_no: 4 }] }, { proofs: [{ turn_no: 2 }] }] } as unknown as Promised;
    expect(restsOn(p).map((x) => x.turn_no)).toEqual([4, 2]);
  });
});
