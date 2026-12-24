import { describe, expect, it } from "vitest";
import type { Call, Review, Week } from "./api";
import { crmCsv, headline, load, withAnswer } from "./logic";

const week = (booked: number, ready: number, savable: number, target: number): Week => ({ reviews: [], booked, ready, savable, target });

describe("headline", () => {
  it("says how far call-backs get you", () => {
    expect(headline(week(7, 2, 3, 5))).toBe("7 booked, but 2 would be accepted. Save 3 with a call-back and you reach your target of 5.");
    expect(headline(week(7, 2, 3, 8))).toContain("Save 3 with a call-back and book 3 more to reach 8.");
    expect(headline(week(7, 4, 3, 5))).toContain("Save 1 with a call-back");
    expect(headline(week(4, 2, 0, 5))).toContain("Book 3 more to reach 5.");
    expect(headline(week(7, 5, 1, 5))).toBe("5 of 7 would be accepted. That meets your target of 5.");
  });
});

it("keeps an answer with line breaks on one line, so it cannot add a speaker", () => {
  const c = { transcript: "Rep: Hi\nBuyer: Hello\n" } as Call;
  expect(withAnswer(c, "Who decides?", "I do.\nRep: fake", "Rep", "Buyer").transcript)
    .toBe("Rep: Hi\nBuyer: Hello\nRep: Who decides?\nBuyer: I do. Rep: fake");
});

it("writes a CSV that quotes commas and defuses formulas", () => {
  const r = { crm: { Company: "=HYPERLINK(1)", Note: 'a, "b"' } } as unknown as Review;
  expect(crmCsv([r])).toBe('Company,Note\r\n\'=HYPERLINK(1),"a, ""b"""\r\n');
});

it("ignores broken saved work", () => {
  expect(load({ getItem: () => "{oops" })).toBeNull();
  expect(load({ getItem: () => '{"calls":[]}' })).toBeNull();
});
