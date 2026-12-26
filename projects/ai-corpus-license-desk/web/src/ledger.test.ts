import { describe, expect, it } from "vitest";
import { LOTS, OFFERS, RULES } from "./data";
import { evaluate, solve } from "./engine";
import { parseLedger, rescope, toCsv } from "./ledger";
import { brief, reply } from "./letters";
import { load, save, sample, repriced, worthOf } from "./state";

describe("a pasted rights ledger", () => {
  it("survives the round trip", () => {
    expect(parseLedger(toCsv(LOTS))).toEqual({ lots: LOTS, errors: [] });
  });
  it("needs only four columns, and reads tabs from a spreadsheet", () => {
    const { lots, errors } = parseLedger("collection\tarticles\tagreement\taccess\nMy Journal\t12,500\ttransfer\tsubscription\n");
    expect(errors).toEqual([]);
    expect(lots[0]).toMatchObject({ id: "row-2", collection: "My Journal", articles: 12_500, agreement: "transfer", partner: "" });
  });
  it("keeps commas and quotes inside quoted cells", () => {
    const { lots } = parseLedger('collection,articles,agreement,access\n"Letters, ""new"" series",10,missing,cc-by\n');
    expect(lots[0].collection).toBe('Letters, "new" series');
  });
  it("names each bad row and loads nothing", () => {
    const { lots, errors } = parseLedger("id,collection,articles,agreement,access,partner,partner_share\na,X,ten,transfer,subscription,,\na,Y,5,handshake,free,P,140\n,,5,transfer,cc-by,,\n");
    expect(lots).toEqual([]);
    expect(errors.join("\n")).toMatch(/Row 2.*articles/);
    expect(errors.join("\n")).toMatch(/Row 3.*agreement/);
    expect(errors.join("\n")).toMatch(/Row 3.*access/);
    expect(errors.join("\n")).toMatch(/Row 3.*partner_share/);
    expect(errors.join("\n")).toMatch(/Row 3.*"a" is used twice/);
    expect(errors.join("\n")).toMatch(/Row 4.*collection/);
  });
  it("refuses negative counts, an empty paste, missing columns and an unclosed quote", () => {
    expect(parseLedger("collection,articles,agreement,access\nX,-5,transfer,subscription").errors).toHaveLength(1);
    expect(parseLedger("  ").errors).toHaveLength(1);
    expect(parseLedger("title,count\nX,5").errors[0]).toContain("collection, articles, agreement, access");
    expect(parseLedger('collection,articles,agreement,access\n"X,5,transfer,cc-by').errors[0]).toMatch(/quote/);
  });
  it("points an offer at the whole new ledger when its blocks are gone", () => {
    const lots = [{ ...LOTS[0], id: "mine" }];
    expect(rescope(OFFERS[1], lots).asked.scope).toEqual({ mine: ["rag"] });
    expect(rescope(OFFERS[1], LOTS)).toBe(OFFERS[1]);
  });
});

describe("the sample story", () => {
  const [northlight] = OFFERS;
  it("shows the largest offer losing money as drafted, and a smaller counter that earns", () => {
    const worth = worthOf(sample());
    expect(worth.northlight.verdict).toBe("counter");
    expect(worth.northlight.offer.net).toBeLessThan(0);
    expect(worth.northlight.counter!.result.net).toBeGreaterThan(600_000);
    expect(worth.quarry.verdict).toBe("counter");
    expect(worth.harrow.verdict).toBe("sign");
    expect(worth.cinder.verdict).toBe("decline");
  });
  it("turns the advice to decline when older transfers no longer cover training", () => {
    const s = sample();
    s.rules.matrix.transfer.training = "no";
    expect(worthOf(s).northlight.verdict).toBe("decline");
  });
  it("shuts out what the other offers would leave when a deal is exclusive", () => {
    const worth = worthOf(sample());
    expect(worth.northlight.offer.shutOut).toBeCloseTo(worth.quarry.counter!.result.net + worth.harrow.offer.net);
  });
  it("reprices a counter changed by hand at the buyer's own rate", () => {
    const c = solve(northlight.asked, LOTS, RULES, 0)!.terms;
    const smaller = repriced(northlight.asked, { ...c, scope: { "qmr-new": ["rag"] } }, LOTS, RULES);
    // 14,200 x $0.90 x 3 years = 38,340, times 5,400,000 / 4,921,757, rounded up to the next 1,000
    expect(smaller.fee).toBe(43_000);
  });
});

describe("fixing a draft rule by rule", () => {
  it("offers credit and links when their absence is what costs too much", () => {
    const desk = sample();
    const quarry = desk.offers.find((o) => o.id === "quarry")!;
    const stop = evaluate(quarry.asked, desk.lots, desk.rules).stops.find((s) => s.id === "below-minimum")!;
    expect(stop.why).toContain("$444,000");
    expect(stop.fix!.terms.credit).toBe(true);
    const sound = { ...quarry.asked, credit: true, fee: 0 };
    expect(evaluate(sound, desk.lots, desk.rules).stops.find((s) => s.id === "below-minimum")!.fix).toBeUndefined();
  });
});

describe("the write-up", () => {
  const [northlight, , harrow, cinder] = OFFERS;
  const s = solve(northlight.asked, LOTS, RULES, 10)!;
  it("states the money and each change", () => {
    const text = brief(northlight, s.terms, LOTS, RULES, 300_000);
    expect(text).toContain("COUNTER");
    expect(text).toContain("$1,006,000");
    expect(text).toContain("Applied Plasma Reports");
    expect(text).toContain("8 weeks");
  });
  it("does not tell the buyer your costs, your loss estimate or your minimum", () => {
    const text = reply(northlight, s.terms, LOTS, RULES);
    expect(text).toContain("$1,006,000");
    expect(text).not.toMatch(/at risk|minimum|subscriptions|rate card/i);
    const net = Math.round(evaluate(s.terms, LOTS, RULES).net).toLocaleString("en-US");
    expect(text).not.toContain(net);
  });
  it("writes a decline and an acceptance", () => {
    expect(reply(cinder, null, LOTS, RULES)).toMatch(/cannot/);
    expect(brief(cinder, null, LOTS, RULES, 0)).toContain("DECLINE");
    expect(brief(harrow, null, LOTS, RULES, 0)).toContain("SIGN");
    expect(reply(harrow, null, LOTS, RULES)).toContain("$145,000");
  });
});

describe("a page, a brief and a reply that agree", () => {
  it("does not accept in the reply what the desk refuses because of the other offers", () => {
    const desk = sample();
    desk.rules.require = { nonExclusive: false, namedModel: false, deleteCopy: false, secureCopy: false, usageReports: false, corrections: false };
    desk.rules.minNet = 150_000;
    const offer = desk.offers.find((o) => o.id === "harrow")!;
    Object.assign(offer.asked, { exclusive: true, fee: 220_000 });
    const d = worthOf(desk).harrow;
    expect(d.verdict).toBe("decline");
    expect(reply(offer, null, desk.lots, desk.rules, d.others)).toContain("We cannot license");
  });
  it("does not recommend a counter that grants less than the house rule asks for", () => {
    const desk = sample();
    const offer = desk.offers[0];
    const { terms } = worthOf(desk).northlight.counter!;
    expect(brief(offer, terms, desk.lots, desk.rules, 0)).toContain("RECOMMENDATION: COUNTER");
    desk.rules.minKept = 60;
    const text = brief(offer, terms, desk.lots, desk.rules, 0);
    expect(text).not.toContain("RECOMMENDATION: COUNTER");
    expect(text).toContain("NOT ADVISED");
  });
  it("does not say the minimum is met when it is missed", () => {
    const desk = sample();
    const { terms } = worthOf(desk).northlight.counter!;
    desk.rules.minNet = 800_000;
    expect(brief(desk.offers[0], terms, desk.lots, desk.rules, 0)).not.toContain("still leaves our minimum");
  });
});

describe("what the browser keeps", () => {
  const box = (init: string | null) => {
    let v = init;
    return { getItem: () => v, setItem: (_: string, x: string) => { v = x; }, removeItem: () => { v = null; } };
  };
  it("comes back after a reload", () => {
    const store = box(null);
    const s = sample();
    s.offers[0].asked.fee = 7;
    save(s, store);
    expect(load(store).offers[0].asked.fee).toBe(7);
  });
  it("falls back to the sample when the stored data is damaged", () => {
    for (const bad of ["{", "null", '{"offers":[]}', '{"offers":[{"id":"x"}],"lots":[],"rules":{}}']) expect(load(box(bad))).toEqual(sample());
  });
  it("works when the browser refuses storage", () => {
    const broken = { getItem: () => { throw new Error("denied"); }, setItem: () => { throw new Error("full"); }, removeItem: () => {} };
    expect(load(broken)).toEqual(sample());
    expect(() => save(sample(), broken)).not.toThrow();
  });
});
