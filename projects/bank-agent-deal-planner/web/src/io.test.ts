import { describe, expect, it } from "vitest";
import { ASSUMPTIONS as A, biggestFirst, plan, redraw, standing, wayIn } from "./engine";
import { fresh, parseCsv, parseDeals, readNumber, replyFacts, salesPlay, weekPlan } from "./io";
import { CAPACITY, sampleDeals } from "./sample";

describe("the sample week", () => {
  it("starts with blocked deals, and biggest first burns hours on them", () => {
    const d = sampleDeals();
    const state = Object.fromEntries(d.map((x) => [x.id, standing(x, A).state]));
    expect(state).toMatchObject({ collections: "redraw", approval: "redraw", hardship: "redraw", offers: "redraw", servicer: "late", disputes: "open" });
    expect(plan(d, CAPACITY, A).chosen.sort()).toEqual(["claims", "disputes", "onboarding", "wealth"]);
    // 620,000 x 20% + 480,000 x 15% + 260,000 x 25% + 140,000 x 10% = 124,000 + 72,000 + 65,000 + 14,000
    expect(plan(d, CAPACITY, A).worth).toBeCloseTo(275_000);
    const g = biggestFirst(d, CAPACITY, A);
    expect(g.worth).toBeLessThan(275_000);
    // collections 16, payment approval 12, payment plans 10 and rate offers 8 all fit in time, and each would be stopped
    expect(g.wasted).toBe(46);
  });
  it("lets the largest deal in after the redraw and pushes one out", () => {
    const d = sampleDeals();
    const fixed = d.map((x) => (x.id === "collections" ? redraw(x, A).deal : x));
    const p = plan(fixed, CAPACITY, A);
    expect(p.chosen).toContain("collections");
    expect(p.chosen).not.toContain("onboarding");
    expect(wayIn(d, "collections", CAPACITY, A)[0]).toMatchObject({ kind: "redraw", enters: true, out: ["onboarding"] });
  });
});

describe("reading what a visitor types", () => {
  const head = "name,region,market,value,now,helped,hours,decision,start,flow";
  it("takes quotes, commas and line breaks in a cell", () => {
    expect(parseCsv('a,"b, ""c""\nd"\r\n1,2')).toEqual([["a", 'b, "c"\nd'], ["1", "2"]]);
    expect(() => parseCsv('a,"b')).toThrow(/never closed/);
  });
  it("keeps good lines and names the fault of each bad one", () => {
    const r = parseDeals(`${head}\n"Bank, one",UK,uk,"$100,000",20,30,4,3,8,voice in ai talk person; sms out system pay_page consent\nTwo,UK,Mars,1,1,1,1,1,1,sms out system notify\nThree,UK,UK,1,1,1,1,1,1,fax out system notify\nFour,UK,UK,abc,1,1,1,1,1,sms out system notify`);
    expect(r.deals).toHaveLength(1);
    expect(r.deals[0]).toMatchObject({ name: "Bank, one", value: 100_000, market: "UK", sponsor: false });
    expect(r.deals[0].flow[0]).toMatchObject({ channel: "voice", by: "ai", person: true, consent: false });
    expect(r.problems.map((x) => x.slice(0, 7))).toEqual(["Line 3:", "Line 4:", "Line 5:"]);
  });
  it("refuses an empty paste, a missing column and inherited names", () => {
    expect(() => parseDeals("")).toThrow(/Missing/);
    expect(() => parseDeals("name\nx")).toThrow(/region/);
    expect(() => parseDeals(`${head}\nx,UK,UK,1,1,1,1,1,1,constructor out ai talk`)).toThrow(/no channel/);
  });
  it("keeps numbers in range", () => {
    expect(readNumber("hours", "4.5")).toBe(4.5);
    for (const [k, v] of [["hours", "4.3"], ["hours", "0"], ["now", "101"], ["decision", "2.5"], ["value", ""], ["value", "1e99"]]) expect(() => readNumber(k, v)).toThrow();
  });
});

describe("what goes out to the regions", () => {
  it("gives the reason and only ways that were tested to work", () => {
    const d = sampleDeals();
    expect(replyFacts(d, "disputes", CAPACITY, A)).toMatchObject({ decision: "in" });
    const f = replyFacts(d, "collections", CAPACITY, A);
    expect(f.decision).toBe("redraw");
    expect(f.reasons.join(" ")).toContain("TCPA");
    expect(replyFacts(d, "servicer", CAPACITY, A)).toMatchObject({ decision: "late", ways: [] });
  });
  it("says when the hours do not fit at all, and does not blame other deals", () => {
    const d = [{ ...sampleDeals()[3], hours: 40 }];
    expect(replyFacts(d, "disputes", CAPACITY, A).reasons[0]).toBe("40 hours do not fit before the decision in week 3, even with no other deal.");
  });
  it("says when a new design alone is not enough", () => {
    const d = sampleDeals().map((x) => (x.id === "collections" ? { ...x, value: 100_000 } : x));
    const f = replyFacts(d, "collections", CAPACITY, A);
    expect(f.ways).toEqual([]);
    expect(f.reasons.at(-1)).toBe("With that changed it would add $13,333 a year, not yet enough to get hours.");
  });
  it("does not add a deal that is already in the list", () => {
    const d = sampleDeals();
    expect(fresh(d, [d[0], { ...d[0], region: "US West" }]).map((x) => x.region)).toEqual(["US West"]);
  });
  it("writes a play with every step and its stops, and a plan with every deal", () => {
    const d = sampleDeals();
    const play = salesPlay(d[0], A);
    expect(play.match(/STOP/g)).toHaveLength(2);
    expect(play).toContain("voice API");
    for (const x of d) expect(weekPlan(d, CAPACITY, A)).toContain(x.name);
  });
});
