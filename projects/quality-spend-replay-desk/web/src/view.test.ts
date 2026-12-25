import { describe, expect, it } from "vitest";
import type { Area, Report } from "./types";
import { aiAnswer, effectText, headline, longestWait, num, warnings } from "./view";

const side = { changes: 10, hours: 400, major: 3, minor: 0, review: 200, pipeline: 50, manual: 40, wait: 90, review_longer: 9, lost: 0 };
const area = (o: Partial<Area> = {}): Area => ({ area: "Direct", bought: [], weeks: 0, limit: 1, now: side, then: side, over: 2, ...o });
const result = { areas: [area()], weeks: 6, excess: 2, hours: 300, hours_now: 400, major: 3, major_now: 3 };
const report = (o: object = {}): Report => ({ advised: { ...result, plan: {}, limits_met: false, weeks_needed: 19 }, mine: null, defects: [], budget: 30, ...o }) as unknown as Report;

describe("sentences", () => {
  it("say what the plan does, also when it does nothing for quality", () => {
    expect(headline(report())).toBe("The advised plan spends 6 of 30 engineer-weeks, saves 100 waiting hours and leaves major defects at customers at 3.");
  });
  it("name the limit that is missed and what it would take", () => {
    expect(warnings(report())).toEqual(["Above the limit for major defects: Direct (3 expected, limit 1).", "Meeting all limits takes 19 engineer-weeks."]);
  });
  it("say so when the limits are met", () => {
    const met = { ...result, areas: [area({ over: 0 })], excess: 0 };
    expect(warnings(report({ advised: { ...met, plan: {}, limits_met: true, weeks_needed: 0 } }))).toEqual(["Each area stays within its limit for major defects."]);
  });
  it("blame unread notes when no budget helps", () => {
    const r = report({ advised: { ...result, plan: {}, limits_met: false, weeks_needed: null }, defects: [{ cause: "", found_by: "customer" }] });
    expect(warnings(r)[1]).toContain("1 customer defect has no known cause");
  });
  it("compare the reader's plan with the advice, and flag overspending", () => {
    expect(warnings(report({ mine: { ...result, hours: 350, major: 4 } })).at(-1)).toBe("Against the advised plan: 50 waiting hours more and 1 more major defect at customers.");
    expect(warnings(report({ mine: { ...result, weeks: 31 } }))[0]).toBe("This plan costs 1 engineer-week more than the budget.");
  });
});

it("names the longest wait of an area", () => {
  expect(longestWait(area())).toBe("review, 20 h");
  expect(longestWait(area({ now: { ...side, wait: 300 } }))).toBe("release day, 30 h");
});
it("writes effects and answers in words", () => {
  expect(effectText({ hours: -10, major: 1, minor: 0 })).toBe("saves 10 h, lets through 1 major");
  expect(effectText({ hours: 0, major: 0, minor: 0 })).toBe("no gain");
  expect(aiAnswer({ area: "x", low_risk: 9, changes: 10, found_major: 0, found_minor: 1, slip_major: 0, slip_minor: 1, hours: 5, answer: "yes" })).toContain("Yes, on trial");
  expect([num(1234.4), num(2.96), num(2.5)]).toEqual(["1,234", "3", "2.5"]);
});
