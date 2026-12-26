import { expect, test } from "vitest";
import { read } from "./parse.ts";
import { find, oneMoreRound } from "./plan.ts";
import { SAMPLE } from "./sample.ts";
import { agreeText, moreText, weighedText } from "./words.ts";

const s = read(SAMPLE).studio!;

test("the page says every plan was weighed only when that is so", () => {
  expect(weighedText(6, true)).toContain("every order");
  expect(weighedText(6, false)).not.toContain("every order");
  expect(weighedText(6, false)).toContain("A cheaper plan may exist");
  expect(weighedText(7, false)).toContain("more than six launches");
});

test("a plan that keeps the dates still names the clients who must agree to a part held or checked", () => {
  const { plan } = find(s, {}, ["late:Osterfield Sport", "late:Brackwater Bank"]);
  expect(agreeText(s, plan)).toEqual(["Larkmoor Grocers to launch without Complaints", "Tessaly Skincare to have Skin claims approved by a person"]);
  expect(agreeText(s, { ...plan, ways: {} })).toEqual([]);
});

test("one more test round names what slips once, and does not call an on-time launch late already", () => {
  const { plan, outcome } = find(s);
  const said = Object.fromEntries(oneMoreRound(s, plan, outcome).map((m) => [m.name, moreText(m)]));
  expect(said["Corvane Motors"]).toBe("it misses its fixed date, $60,000 more.");
  expect(said["Wrenholt Hotels"]).toBe("Brackwater Bank slips, $6,000 more.");
  expect(moreText({ name: "A", hit: ["A", "B"], fixedMissed: ["A"], extra: 5 })).toBe("it misses its fixed date, B slips, $5 more.");
  expect(moreText({ name: "A", hit: [], fixedMissed: [], extra: 0 })).toBe("no date is lost.");
});
