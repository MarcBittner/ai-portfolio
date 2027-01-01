import { describe, expect, it } from "vitest";
import { sentence, type Totals } from "../src/sentence.js";

const totals: Totals = { pages: 11, stops: [], readAgain: [], calledTwice: false, cents: 7, lostCents: 0, largeCents: 14, seconds: 31 };

describe("the one sentence", () => {
  it("does not speak of a page 0 when the stop came before any page was finished", () => {
    const text = sentence({ ...totals, stops: [{ after: 0, reading: null }] });
    expect(text).toMatch(/^Stopped before the first page was finished/);
    expect(text).not.toMatch(/page 0/);
  });

  it("claims no page was read twice only when that is so", () => {
    const stops = [{ after: 6, reading: null }];
    expect(sentence({ ...totals, stops })).toContain("no page was read twice");
    expect(sentence({ ...totals, stops, calledTwice: true })).toContain("no finished page was read again");
    expect(sentence({ ...totals, stops, readAgain: [7], calledTwice: true, lostCents: 0.3 })).toContain("page 7 was being read at a stop and was read again (0.30 cents lost, counted)");
  });

  it("speaks of several pages in the plural", () => {
    const text = sentence({ ...totals, stops: [{ after: 1, reading: 2 }, { after: 5, reading: 6 }], readAgain: [2, 6], calledTwice: true });
    expect(text).toContain("Stopped 2 times, after pages 1 and 5 of 11");
    expect(text).toContain("pages 2 and 6 were being read at a stop and were read again");
  });

  it("says more, less or the same", () => {
    expect(sentence(totals)).toContain("7.0 cents less than with the large model everywhere");
    expect(sentence({ ...totals, cents: 15 })).toContain("1.0 cents more than");
    expect(sentence({ ...totals, cents: 14 })).toContain("the same as with the large model everywhere");
  });
});
