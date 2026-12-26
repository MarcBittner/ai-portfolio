import { describe, expect, it } from "vitest";
import {
  cardValue, cellStatus, counterFee, decide, evaluate, explainChanges, solve,
  type HouseRules, type Lot, type Terms, type Use,
} from "./engine";

// Round numbers, so that each expected figure below can be worked out on paper.
const rules: HouseRules = {
  matrix: {
    "transfer-ai": { research: "yes", rag: "yes", training: "yes", resale: "yes" },
    transfer: { research: "yes", rag: "yes", training: "yes", resale: "ask" },
    license: { research: "yes", rag: "ask", training: "no", resale: "no" },
    missing: { research: "ask", rag: "ask", training: "ask", resale: "no" },
    none: { research: "no", rag: "no", training: "no", resale: "no" },
  },
  rates: { research: 0.2, rag: 1, training: 2, resale: 2, delivery: 0.1 },
  uplift: { anyModel: 1.5, keepCopy: 1.2, exclusive: 1.5, figures: 1.1 },
  loss: { research: 0, training: 0.5, ragLinked: 1, ragOpen: 4, resale: 6 },
  clearance: {
    "transfer-ai": { flat: 0, perArticle: 0, weeks: 0 },
    transfer: { flat: 25_000, perArticle: 0, weeks: 4 },
    license: { flat: 5_000, perArticle: 4, weeks: 30 },
    missing: { flat: 10_000, perArticle: 3, weeks: 26 },
    none: { flat: 0, perArticle: 0, weeks: 0 },
  },
  partner: { flat: 15_000, perArticle: 0, weeks: 8 },
  keepYears: 5, setup: 10_000, minNet: 50_000, minKept: 25,
  require: { nonExclusive: true, namedModel: true, deleteCopy: true, secureCopy: true, usageReports: true, corrections: true },
};

const lot = (id: string, over: Partial<Lot> = {}): Lot => ({
  id, collection: id, years: "2000-2020", articles: 10_000, agreement: "transfer-ai", access: "subscription",
  partner: "", partnerShare: 0, partnerConsent: false, thirdPartyFigures: false, subscriptionRevenue: 0, ...over,
});
const a = lot("a", { subscriptionRevenue: 1_000_000 });
const c = lot("c", { articles: 5_000, access: "cc-by", agreement: "license" });
const d = lot("d", { agreement: "missing" });
const e = lot("e", { partner: "Institute", partnerShare: 40 });

const safe: Terms = {
  scope: {}, clear: [], fee: 0, years: 2, commercial: true, exclusive: false, anyModel: false, keepCopy: false,
  bulk: false, audit: true, namedHosts: true, usageReports: true, corrections: true, credit: true, figures: false,
};
const terms = (over: Partial<Terms>): Terms => ({ ...safe, ...over });
const ids = (t: Terms, lots: Lot[]) => evaluate(t, lots, rules).stops.map((s) => s.id);

describe("who holds the right", () => {
  it("reads the author agreement, not the journal", () => {
    expect(cellStatus(a, "resale", true, rules).status).toBe("yes");
    expect(cellStatus(lot("x", { agreement: "transfer" }), "resale", true, rules).status).toBe("ask");
    expect(cellStatus(lot("x", { agreement: "license" }), "training", true, rules).status).toBe("no");
  });
  it("has no right to sell in CC BY and public domain articles", () => {
    expect(cellStatus(c, "training", true, rules).status).toBe("free");
    expect(cellStatus(lot("x", { access: "public-domain", agreement: "none" }), "resale", true, rules).status).toBe("free");
  });
  it("lets a CC BY-NC-ND article through only for a non-commercial reader, or when the authors gave the right", () => {
    const nc = lot("x", { access: "cc-by-nc-nd", agreement: "license" });
    expect(cellStatus(nc, "training", true, rules).status).toBe("no");
    expect(cellStatus({ ...nc, agreement: "none" }, "research", false, rules).status).toBe("free");
    expect(cellStatus({ ...nc, agreement: "none" }, "research", true, rules).status).toBe("no");
    expect(cellStatus({ ...nc, agreement: "transfer-ai" }, "training", true, rules).status).toBe("yes");
  });
  it("asks the partner even when the authors agreed, and stops asking once consent is on file", () => {
    expect(cellStatus(e, "rag", true, rules).status).toBe("ask");
    expect(cellStatus({ ...e, partnerConsent: true }, "rag", true, rules).status).toBe("yes");
  });
});

describe("rate card", () => {
  it("adds yearly uses over the term and training once", () => {
    // rag 10,000 x $1 x 2 years = 20,000; training 10,000 x $2 = 20,000
    expect(cardValue(terms({ scope: { a: ["rag", "training"] } }), [a], rules)).toBe(40_000);
  });
  it("charges more for wider terms", () => {
    // (20,000 + 20,000 x 1.5) x 1.2 x 1.5 x 1.1 = 99,000
    const wide = terms({ scope: { a: ["rag", "training"] }, anyModel: true, keepCopy: true, exclusive: true, figures: true });
    expect(cardValue(wide, [a], rules)).toBeCloseTo(99_000);
  });
  it("charges only delivery for open articles, once, whatever the uses", () => {
    // 5,000 x $0.10 x 2 years
    expect(cardValue(terms({ scope: { c: ["rag", "training"] }, exclusive: true }), [c], rules)).toBe(1_000);
  });
});

describe("what the offer is worth", () => {
  const asked = terms({ scope: { a: ["rag", "training"], d: ["rag", "resale"] }, fee: 200_000, credit: false });
  it("takes off the money paid for rights not held, and the subscriptions put at risk", () => {
    // Card: a 40,000 + d (20,000 + 40,000) = 100,000, so the buyer pays twice the card.
    // d is 60,000 of card = 120,000 of fee. Risk: 4% x $1m x 2 years = 80,000. Set-up 10,000.
    const r = evaluate(asked, [a, d], rules);
    expect(r.notHeld).toBeCloseTo(120_000);
    expect(r.atRisk).toBeCloseTo(80_000);
    expect(r.net).toBeCloseTo(-10_000);
  });
  it("counts the risk over the longer horizon when the buyer keeps its copy", () => {
    // 4% x $1m x 5 years
    expect(evaluate({ ...asked, keepCopy: true }, [a, d], rules).atRisk).toBeCloseTo(200_000);
  });
  it("counts one loss per block, the largest, not one per use", () => {
    // resale 6% beats rag 1% and training 0.5%: 6% x $1m x 2
    const t = terms({ scope: { a: ["rag", "training", "resale"] }, fee: 1 });
    expect(evaluate(t, [a], rules).atRisk).toBeCloseTo(120_000);
  });
  it("pays the partner its share and the cost of asking", () => {
    // fee 100,000; 40% to the partner; 15,000 to clear; 10,000 set-up
    const r = evaluate(terms({ scope: { e: ["training"] }, clear: ["e"], fee: 100_000 }), [e], rules);
    expect(r.partnerPaid).toBeCloseTo(40_000);
    expect(r.clearing).toBe(15_000);
    expect(r.weeks).toBe(8);
    expect(r.net).toBeCloseTo(35_000);
  });
  it("charges exclusivity with the other offers it shuts out", () => {
    const t = terms({ scope: { a: ["training"] }, fee: 100_000 });
    const open = evaluate(t, [a], rules, 30_000);
    expect(open.shutOut).toBe(0);
    expect(evaluate({ ...t, exclusive: true }, [a], rules, 30_000).shutOut).toBe(30_000);
  });
  it("says how wrong the loss assumption may be before the deal misses the minimum", () => {
    // fee 100,000 - set-up 10,000 - minimum 50,000 = 40,000 over a risk of 20,000
    expect(evaluate(terms({ scope: { a: ["rag"] }, fee: 100_000 }), [a], rules).breakEven).toBeCloseTo(2);
  });
});

describe("hard stops", () => {
  it("passes a clean deal", () => {
    expect(ids(terms({ scope: { a: ["rag", "training"] }, fee: 200_000 }), [a])).toEqual([]);
  });
  it("stops rights not held and rights not yet asked for", () => {
    const t = terms({ scope: { a: ["training"], d: ["rag", "resale"] }, fee: 900_000 });
    expect(ids(t, [a, d])).toEqual(["not-ours", "ask-first"]);
    expect(ids({ ...t, scope: { a: ["training"], d: ["rag"] }, clear: ["d"] }, [a, d])).toEqual([]);
  });
  it("stops each unsafe clause, and only where it matters", () => {
    const t = terms({ scope: { a: ["training"] }, fee: 900_000 });
    expect(ids({ ...t, anyModel: true }, [a])).toEqual(["any-model"]);
    expect(ids({ ...t, scope: { a: ["rag"] }, anyModel: true }, [a])).toEqual([]);
    expect(ids({ ...t, exclusive: true }, [a])).toEqual(["exclusive"]);
    expect(ids({ ...t, keepCopy: true }, [a])).toEqual(["keep-copy"]);
    expect(ids({ ...t, bulk: true, audit: false }, [a])).toEqual(["no-audit"]);
    expect(ids({ ...t, audit: false }, [a])).toEqual([]);
    expect(ids({ ...t, usageReports: false, corrections: false }, [a])).toEqual([]);
    expect(ids({ ...t, scope: { a: ["rag"] }, usageReports: false, corrections: false }, [a])).toEqual(["no-usage", "no-corrections"]);
    expect(ids({ ...t, scope: { a: ["rag"], c: ["rag"] }, credit: false }, [a, c])).toEqual(["no-credit"]);
    expect(ids({ ...t, figures: true }, [{ ...a, thirdPartyFigures: true }])).toEqual(["figures"]);
  });
  it("cannot promise exclusivity over open articles even when the house rule is off", () => {
    const off = { ...rules, require: { ...rules.require, nonExclusive: false } };
    const t = terms({ scope: { a: ["training"], c: ["training"] }, fee: 900_000, exclusive: true });
    expect(evaluate(t, [a, c], off).stops.map((s) => s.id)).toEqual(["exclusive"]);
    expect(evaluate({ ...t, scope: { a: ["training"] } }, [a, c], off).stops).toEqual([]);
  });
  it("stops a price under the card and a deal under the minimum", () => {
    expect(ids(terms({ scope: { a: ["training"] }, fee: 15_000 }), [a])).toEqual(["below-card", "below-minimum"]);
    expect(ids(terms({ fee: 90_000 }), [a])).toEqual(["empty"]);
  });
});

describe("the counter-offer", () => {
  const asked = terms({ scope: { a: ["rag", "training"], d: ["rag", "resale"] }, fee: 200_000, credit: false });
  it("keeps what pays, at the buyer's own rate", () => {
    // Keep a: fee 40,000 x 2 = 80,000. Credit lowers the risk to 1% x $1m x 2 = 20,000. Set-up 10,000.
    const s = solve(asked, [a, d], rules, 10)!;
    expect(s.terms.scope).toEqual({ a: ["rag", "training"] });
    expect(s.terms.credit).toBe(true);
    expect(s.terms.fee).toBe(80_000);
    expect(s.result.net).toBeCloseTo(50_000);
    expect(s.result.stops).toEqual([]);
  });
  it("waits for clearance only when it pays and only inside the deadline", () => {
    // e: training card 20,000 x rate 5 = 100,000; less 40% and 15,000 = 45,000 gained, after 8 weeks.
    const t = terms({ scope: { a: ["training"], e: ["training"] }, fee: 200_000 });
    expect(solve(t, [a, e], rules, 0)!.terms.scope).toEqual({ a: ["training"] });
    const waits = solve(t, [a, e], rules, 8)!;
    expect(waits.terms.scope).toEqual({ a: ["training"], e: ["training"] });
    expect(waits.terms.clear).toEqual(["e"]);
    expect(waits.result.weeks).toBe(8);
    // At the card rate the same block earns 12,000 and costs 15,000 to clear.
    expect(solve({ ...t, fee: 40_000 }, [a, e], rules, 8)!.terms.scope).toEqual({ a: ["training"] });
  });
  it("drops a right the society holds when it costs more subscriptions than it earns", () => {
    // resale 10,000 x $2 x 2 = 40,000 against 6% - 0.5% of $2m = 110,000
    const s = solve(terms({ scope: { a: ["training", "resale"] }, fee: 60_000 }), [a], rules, 0)!;
    expect(s.terms.scope).toEqual({ a: ["training"] });
  });
  it("raises an offer under the card to the card, never the other way", () => {
    const t = terms({ scope: { a: ["training"] }, fee: 5_000 });
    expect(counterFee(t, t, [a], rules)).toBe(20_000);
    expect(counterFee({ ...t, fee: 60_000 }, t, [a], rules)).toBe(60_000);
  });
  it("leaves a sound offer alone", () => {
    const t = terms({ scope: { a: ["rag", "training"] }, fee: 200_000 });
    expect(solve(t, [a], rules, 0)!.terms).toEqual(t);
  });
  it("explains each cut with the money it moves", () => {
    const s = solve(asked, [a, d], rules, 10)!;
    const text = explainChanges(asked, s.terms, [a, d], rules, 10).map((x) => x.why).join("\n");
    expect(text).toContain("26 weeks");
    expect(text).toMatch(/not ours|do not hold/i);
  });
  it("finds the same best net as trying each possible counter", () => {
    let seed = 7;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const pick = <T,>(xs: T[]) => xs[Math.floor(rnd() * xs.length)];
    const bool = () => rnd() < 0.5;
    const subsets = (u: Use[]) => u.reduce<Use[][]>((acc, x) => [...acc, ...acc.map((s) => [...s, x])], [[]]);
    let compared = 0;
    for (let n = 0; n < 60; n++) {
      const lots = ["p", "q"].map((id) => lot(id, {
        articles: 1_000 * Math.ceil(rnd() * 40), agreement: pick(["transfer-ai", "transfer", "license", "missing"]),
        access: pick(["subscription", "subscription", "cc-by"]), partner: rnd() < 0.3 ? "Institute" : "", partnerShare: 30,
        thirdPartyFigures: bool(), subscriptionRevenue: Math.round(rnd() * 800_000),
      }));
      const uses = pick<Use[]>([["rag", "training"], ["rag", "resale"], ["research", "training"]]);
      const r = { ...rules, require: { ...rules.require, nonExclusive: bool(), namedModel: bool(), deleteCopy: bool() } };
      const ask = terms({
        scope: { p: uses, q: uses }, fee: Math.round(rnd() * 500_000), exclusive: bool(), anyModel: bool(),
        keepCopy: bool(), credit: bool(), figures: bool(), usageReports: bool(),
      });
      const others = 20_000;
      let best = -Infinity;
      const flags = (["exclusive", "anyModel", "keepCopy", "figures"] as const).filter((k) => ask[k]);
      const guards = (["credit", "usageReports"] as const).filter((k) => !ask[k]);
      for (let m = 0; m < 1 << (flags.length + guards.length); m++) {
        const t = { ...ask };
        flags.forEach((k, i) => { if (m & (1 << i)) t[k] = false; });
        guards.forEach((k, i) => { if (m & (1 << (flags.length + i))) t[k] = true; });
        for (const p of subsets(uses)) for (const q of subsets(uses)) for (const clear of [[], ["p"], ["q"], ["p", "q"]]) {
          const x: Terms = { ...t, scope: { ...(p.length ? { p } : {}), ...(q.length ? { q } : {}) }, clear };
          x.fee = counterFee(ask, x, lots, r);
          const res = evaluate(x, lots, r, others);
          if (res.stops.some((s) => s.id !== "below-minimum") || res.weeks > 10) continue;
          best = Math.max(best, res.net);
        }
      }
      const s = solve(ask, lots, r, 10, others);
      // Null means that no block pays for itself, so each counter loses at least the set-up cost.
      if (!s) { expect(best).toBeLessThanOrEqual(-r.setup + 1_000); continue; }
      compared++;
      expect(s.result.stops.filter((x) => x.id !== "below-minimum")).toEqual([]);
      // The fee is rounded up to the next $1,000, so two equal counters can differ by that much.
      expect(Math.abs(s.result.net - best)).toBeLessThanOrEqual(1_000);
    }
    expect(compared).toBeGreaterThan(40);
  });
});

describe("sign, counter or decline", () => {
  it("signs what already passes", () => {
    expect(decide(terms({ scope: { a: ["rag", "training"] }, fee: 200_000 }), [a], rules, 0).verdict).toBe("sign");
  });
  it("counters what can be repaired", () => {
    const t = terms({ scope: { a: ["rag", "training"] }, fee: 200_000, keepCopy: true });
    expect(decide(t, [a], rules, 0).verdict).toBe("counter");
  });
  it("declines when nothing asked for is ours to grant, however large the fee", () => {
    const x = decide(terms({ scope: { d: ["resale"] }, fee: 9_000_000 }), [d], rules, 52);
    expect(x.verdict).toBe("decline");
  });
  it("declines when the best counter misses the minimum", () => {
    const t = terms({ scope: { a: ["training"] }, fee: 30_000 });
    expect(decide(t, [a], rules, 0).verdict).toBe("decline");
  });
  it("declines when too little of the request is left", () => {
    // a is 20,000 of card; the resale asked for is 200,000 x $2 x 2 years = 800,000
    const big = lot("big", { articles: 200_000, agreement: "none" });
    const x = decide(terms({ scope: { a: ["training"], big: ["resale"] }, fee: 9_000_000 }), [a, big], rules, 0);
    expect(x.verdict).toBe("decline");
    expect(x.reason).toContain("%");
  });
});
