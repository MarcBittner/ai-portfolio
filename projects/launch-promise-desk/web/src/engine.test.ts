import { describe, expect, it } from "vitest";
import { dateOf, dayOf } from "./calendar";
import { evaluate, productAsks, bestOrder, bestPackage, singleMoves } from "./engine";
import { languageGap, wilsonLower } from "./evidence";
import type { Board, Capability, Deal, Person } from "./types";

// Every expected day below was worked out on paper first. Day 0 is Monday 4 January 2027 and only weekdays count.
const ALL: Person = { id: "p", name: "Generalist", skills: ["scoping", "integration", "language", "platform"], daysPerWeek: 5, away: [] };
const ready = (id: string, kind: Capability["kind"]): Capability =>
  ({ id, kind, name: id, ready: true, skill: "integration", ownDays: null, productDate: null });
const deal = (id: string, over: Partial<Deal> = {}): Deal => ({
  id, name: id, market: "am", stage: "signed", languages: ["en"], channels: ["chat"], systems: ["crm"], hosting: "rule",
  askedDate: "2027-01-21", value: 100000, chance: 50, penaltyPerWeek: 1000, toleranceWeeks: 1, canFollow: [], doneSteps: [], ...over,
});
const board = (over: Partial<Board> = {}): Board => ({
  version: 1, asOf: "2027-01-04", overrunPct: 0, protectSigned: false,
  effort: { scoping: 1, security: 2, connect: 3, acceptance: 2, pilot: 5 },
  people: [ALL], partners: [],
  markets: [{ id: "am", name: "Armenia", inCountry: false }, { id: "kz", name: "Kazakhstan", inCountry: true }],
  languages: [{ id: "en", name: "English" }, { id: "kk", name: "Kazakh" }],
  capabilities: [ready("lang-en-text", "language"), ready("lang-en-voice", "language"), ready("sys-crm", "system"), ready("sys-telephony", "system")],
  deals: [deal("a")], fires: [], order: ["a"], taken: [], ...over,
});
const cap = (over: Partial<Capability>): Capability =>
  ({ id: "lang-kk-text", kind: "language", name: "Kazakh text", ready: false, skill: "language", ownDays: 5, productDate: null, ...over });
const live = (b: Board, id: string) => evaluate(b).deals.find((d) => d.id === id)!;

describe("calendar", () => {
  it("counts weekdays only and moves weekends the safe way", () => {
    expect(dateOf("2027-01-04", 13)).toBe("2027-01-21");
    expect(dayOf("2027-01-04", "2027-01-21")).toBe(13);
    expect(dayOf("2027-01-04", "2027-01-23")).toBe(14); // a Saturday deadline is really Friday
    expect(dayOf("2027-01-04", "2027-01-23", "next")).toBe(15); // a Saturday delivery is usable on Monday
    expect(dayOf("2027-01-04", "2026-12-28")).toBe(-5);
  });
});

describe("one launch", () => {
  it("runs scoping 1, security 2, connect 3, acceptance 2, pilot 5", () => {
    expect(live(board(), "a")).toMatchObject({ safeDay: 13, planDay: 13, verdict: "safe", risk: 0 });
  });
  it("takes a day longer when the person works four days a week", () => {
    expect(live(board({ people: [{ ...ALL, daysPerWeek: 4 }] }), "a").safeDay).toBe(14);
  });
  it("resumes a task after leave", () => {
    // connect would use days 3,4,5; leave on day 4 (Friday 8 January) moves everything by one.
    expect(live(board({ people: [{ ...ALL, away: [{ from: "2027-01-08", to: "2027-01-08" }] }] }), "a").safeDay).toBe(14);
  });
  it("adds the telephony connection to a voice launch that forgot it", () => {
    const d = live(board({ deals: [deal("a", { channels: ["voice"] })] }), "a");
    expect(d.safeDay).toBe(16);
    expect(d.assumed).toEqual(["telephony"]);
  });
  it("skips steps already signed off", () => {
    expect(live(board({ deals: [deal("a", { doneSteps: ["scoping", "security"] })] }), "a").safeDay).toBe(10);
  });
});

describe("the overrun margin", () => {
  it("rounds each task up: 2+3+5+3 and an unchanged pilot", () => {
    expect(live(board({ overrunPct: 50 }), "a")).toMatchObject({ planDay: 13, safeDay: 18 });
  });
  it("does not round 10 days plus 10% up to 12", () => {
    const b = board({ overrunPct: 10, effort: { scoping: 10, security: 10, connect: 10, acceptance: 10, pilot: 5 } });
    expect(live(b, "a").safeDay).toBe(49);
  });
  it("separates safe, tight and late", () => {
    const v = (day: number) => live(board({ overrunPct: 50, deals: [deal("a", { askedDate: dateOf("2027-01-04", day) })] }), "a").verdict;
    expect([v(18), v(17), v(13), v(12)]).toEqual(["safe", "tight", "tight", "late"]);
  });
});

describe("customers share people", () => {
  const two = board({ deals: [deal("a"), deal("b", { penaltyPerWeek: 9000 })], order: ["a", "b"] });
  it("starts the second when the first reaches its pilot", () => {
    expect(live(two, "b").safeDay).toBe(21);
    expect(evaluate(two).total).toBe(18000); // 8 days late is 2 started weeks
  });
  it("finds that the costlier promise should go first", () => {
    const best = bestOrder(two);
    expect(best.order).toEqual(["b", "a"]);
    expect(best.total).toBe(2000);
  });
  it("puts an escalation before all launches and explains every day until go-live", () => {
    const d = live(board({ fires: [{ id: "f", customer: "Live", what: "", skill: "integration", days: 3 }] }), "a");
    expect(d.safeDay).toBe(16);
    expect(d.causes).toMatchObject({ fire: 3, own: 8, pilot: 5 });
  });
  it("names the other customer when that is what a date waits for", () => {
    const d = live(two, "b");
    expect(d.causes).toMatchObject({ other: 8, own: 8, pilot: 5 });
    expect(d.reason).toContain("a");
  });
  it("pauses long work for what was booked first, and fills the days before it", () => {
    // L is booked on days 6 and 7 for a's acceptance. Tuning Kazakh for b (scoped on day 6, so from day 7)
    // takes days 8 to 12; b's connection ends on day 12, acceptance is 13 and 14, pilot to day 20.
    const people: Person[] = [
      { ...ALL, id: "x", name: "X", skills: ["scoping", "integration", "platform"] }, { ...ALL, id: "l", name: "L", skills: ["language"] }];
    const b = board({ people, capabilities: [...board().capabilities, cap({})], deals: [deal("a"), deal("b", { languages: ["kk"] })], order: ["a", "b"] });
    expect(live(b, "b").safeDay).toBe(20);
    expect(live(b, "b").causes).toMatchObject({ other: 7, own: 3, capability: 5, pilot: 5 });
    // With b first, a's acceptance waits for tuning (days 1 to 5) and b's acceptance (6, 7).
    const swapped = evaluate({ ...b, order: ["b", "a"] });
    expect(swapped.deals.map((d) => d.safeDay)).toEqual([13, 19]);
  });
  it("pays for a shared language once", () => {
    const people: Person[] = [
      { ...ALL, id: "x", name: "X", skills: ["scoping", "integration", "platform"] }, { ...ALL, id: "l", name: "L", skills: ["language"] }];
    const b = board({ people, capabilities: [...board().capabilities, cap({})],
      deals: [deal("a", { languages: ["kk"] }), deal("b", { languages: ["kk"] })], order: ["a", "b"] });
    expect([live(b, "a").safeDay, live(b, "b").safeDay]).toEqual([13, 19]);
    expect(evaluate(b).tasks.filter((t) => t.cap === "lang-kk-text")).toHaveLength(1);
  });
});

describe("hosting and the Product team", () => {
  const kz = (c: Partial<Capability>) => board({ deals: [deal("a", { market: "kz" })],
    capabilities: [...board().capabilities, cap({ id: "host-kz", kind: "hosting", name: "Hosting in Kazakhstan", skill: "platform", ...c })] });
  it("gives no date and books no work when nobody can deliver a missing part", () => {
    const b = kz({ ownDays: null });
    expect(live(b, "a")).toMatchObject({ safeDay: null, verdict: "blocked", risk: 12000 });
    expect(evaluate(b).tasks).toHaveLength(0);
  });
  it("waits for Product when that is sooner, builds when it is not", () => {
    expect(live(kz({ ownDays: 4, productDate: dateOf("2027-01-04", 3) }), "a").safeDay).toBe(13);
    expect(live(kz({ ownDays: 4, productDate: dateOf("2027-01-04", 40) }), "a").safeDay).toBe(17);
    expect(live(kz({ ownDays: null, productDate: dateOf("2027-01-04", 20) }), "a").safeDay).toBe(30);
  });
  it("treats a language missing from the catalogue as blocked, not as ready", () => {
    expect(live(board({ deals: [deal("a", { languages: ["zz"] })] }), "a").verdict).toBe("blocked");
  });
  it("finds the latest delivery date that still saves the money", () => {
    // Connect cannot start before day 3; go-live is delivery + 10, so delivery on day 3 is the last that meets day 13.
    const ask = productAsks(kz({ ownDays: null }))[0];
    expect(ask).toMatchObject({ cap: "host-kz", saved: 12000, neededBy: 3, unblocks: ["a"] });
  });
});

describe("open deals", () => {
  it("cost nothing inside the customer's patience and the whole expected value after it", () => {
    const at = (day: number) => live(board({ deals: [deal("a", { stage: "open", askedDate: dateOf("2027-01-04", day) })] }), "a").risk;
    expect(at(8)).toBe(0); // five days late, one week tolerated
    expect(at(7)).toBe(50000);
  });
});

describe("moves", () => {
  const voice = board({
    capabilities: [...board().capabilities, cap({ id: "lang-kk-voice", name: "Kazakh voice", ownDays: 20 }), ready("lang-kk-text", "language")],
    deals: [deal("a", { languages: ["kk"], channels: ["chat", "voice"], canFollow: [{ item: "channel:voice", price: 700 }] })],
  });
  it("moves voice to a second release and still plans the work after launch", () => {
    // One person: scoping 1, voice 20, security 2, two connections 6, acceptance 2, pilot 5.
    expect(live(voice, "a")).toMatchObject({ safeDay: 36, risk: 5000 });
    const after = evaluate({ ...voice, taken: [{ kind: "later", deal: "a", item: "channel:voice" }] });
    expect(after.deals[0]).toMatchObject({ safeDay: 13, secondRelease: 37 }); // 13 + voice 20 + telephony 3 + half acceptance 1
    expect(after.total).toBe(700);
  });
  it("dates a second release that needs no new part, such as email next to chat in the same language", () => {
    // Go-live on day 13, then half the acceptance: 1 day.
    const b = board({ deals: [deal("a", { channels: ["chat", "email"] })], taken: [{ kind: "later", deal: "a", item: "channel:email" }] });
    expect(live(b, "a")).toMatchObject({ safeDay: 13, secondRelease: 14 });
  });
  it("moves telephony out together with voice, and never without it", () => {
    const b = board({ deals: [deal("a", { channels: ["chat", "voice"], systems: ["crm", "telephony"], canFollow: [{ item: "system:telephony", price: 0 }] })] });
    expect(live({ ...b, taken: [{ kind: "later", deal: "a", item: "channel:voice" }] }, "a").safeDay).toBe(13); // no telephony connection before launch
    expect(singleMoves(b).filter((m) => m.move.kind === "later")).toHaveLength(0);
  });
  it("stops at its deadline with a plan that is no worse, and says it did not finish", () => {
    expect(bestPackage(voice, 0)).toMatchObject({ finished: false, before: 5000, after: 5000 });
    expect(bestPackage(voice).finished).toBe(true);
  });
  it("refuses to leave a launch with no channel at all", () => {
    const only = { ...voice, deals: [{ ...voice.deals[0], channels: ["voice" as const] }] };
    expect(singleMoves(only).filter((m) => m.move.kind === "later")).toHaveLength(0);
  });
  it("counts a partner's whole booking, used or not", () => {
    const b = board({ partners: [{ id: "x", name: "X", skill: "integration", ratePerDay: 100, daysPerWeek: 5, weeks: 2, startsInDays: 0 }] });
    expect(singleMoves(b).find((m) => m.move.kind === "partner")).toMatchObject({ net: 1000, cost: 1000 });
  });
  it("recommends the cheapest package and says what each step is worth", () => {
    const p = bestPackage(voice);
    expect(p.moves).toEqual([{ kind: "later", deal: "a", item: "channel:voice" }]);
    expect(p).toMatchObject({ before: 5000, after: 700, worth: [4300] });
  });
  it("will not trade away a signed date that holds today unless told it may", () => {
    // a holds on day 13. Putting b first saves 18000 - 2000 but breaks a's signed date.
    const b = board({ deals: [deal("a"), deal("b", { penaltyPerWeek: 9000 })], order: ["a", "b"], protectSigned: true });
    expect(bestPackage(b).moves).toEqual([]);
    expect(singleMoves(b).some((m) => m.move.kind === "reorder")).toBe(false);
    expect(bestPackage({ ...b, protectSigned: false })).toMatchObject({ after: 2000, moves: [{ kind: "reorder", order: ["b", "a"] }] });
  });
  it("recommends nothing when nothing helps", () => {
    expect(bestPackage(board()).moves).toEqual([]);
  });
});

describe("the order search", () => {
  it("matches trying every order by brute force on 60 random boards", () => {
    let seed = 7;
    const r = (n: number) => (seed = (seed * 48271) % 2147483647) % n;
    const perms = (xs: string[]): string[][] => xs.length < 2 ? [xs] : xs.flatMap((x) => perms(xs.filter((y) => y !== x)).map((p) => [x, ...p]));
    for (let i = 0; i < 60; i++) {
      const deals = ["a", "b", "c", "d", "e"].map((id) => deal(id, {
        penaltyPerWeek: 1000 * (1 + r(9)), askedDate: dateOf("2027-01-04", 10 + r(30)), languages: [r(2) ? "en" : "kk"],
        stage: r(3) ? "signed" : "open", toleranceWeeks: r(4), market: r(3) ? "am" : "kz", hosting: r(9) ? "rule" : "customer-site",
        systems: r(2) ? ["crm"] : ["crm", "erp"], channels: r(3) ? ["chat"] : ["chat", "voice"], doneSteps: r(3) ? [] : ["scoping"] }));
      const b = board({ deals, order: deals.map((d) => d.id), overrunPct: r(40), fires: r(2) ? [{ id: "f", customer: "Live", what: "", skill: "language", days: 1 + r(8) }] : [],
        capabilities: [...board().capabilities, cap({ ownDays: 1 + r(9) }), cap({ id: "lang-kk-voice", ownDays: 1 + r(12) }),
          cap({ id: "host-kz", kind: "hosting", skill: "platform", ownDays: 1 + r(9) }),
          cap({ id: "sys-erp", kind: "system", skill: "integration", ownDays: 1 + r(6), productDate: r(2) ? dateOf("2027-01-04", r(30)) : null })],
        people: [{ ...ALL, daysPerWeek: 3 + r(3) }, { ...ALL, id: "q", skills: ["language", "scoping"], daysPerWeek: 3 }] });
      const brute = Math.min(...perms(b.order).map((order) => evaluate({ ...b, order }).total));
      expect(bestOrder(b).total).toBe(brute);
    }
  });
  it("accounts for every day before go-live, for every customer", () => {
    const b = board({ deals: ["a", "b", "c"].map((id) => deal(id, { languages: ["kk"] })), order: ["a", "b", "c"], overrunPct: 30,
      capabilities: [...board().capabilities, cap({})], fires: [{ id: "f", customer: "Live", what: "", skill: "language", days: 4 }] });
    for (const d of evaluate(b).deals) expect(Object.values(d.causes).reduce((x, y) => x + y, 0)).toBe(d.safeDay);
  });
});

describe("measured accuracy", () => {
  it("does not take 184 of 200 as proof of 90%", () => {
    // p=0.92, z=1.645: (0.92 + 0.006765 - 0.032273) / 1.013530 = 0.8826
    expect(wilsonLower(184, 200)).toBeCloseTo(0.8826, 3);
    expect(languageGap({ passed: 184, total: 200, bar: 90 }, 15).state).toBe("unproven");
  });
  it("asks for tuning below the bar, more calls just above it, and nothing once proven", () => {
    expect(languageGap({ passed: 160, total: 200, bar: 90 }, 15)).toMatchObject({ state: "below", days: 15 });
    expect(languageGap({ passed: 390, total: 400, bar: 90 }, 15)).toMatchObject({ state: "proven", days: 0 });
    const g = languageGap({ passed: 184, total: 200, bar: 90 }, 15);
    expect(wilsonLower(0.92 * (200 + g.moreCalls), 200 + g.moreCalls)).toBeGreaterThanOrEqual(0.9);
    expect(wilsonLower(0.92 * (199 + g.moreCalls), 199 + g.moreCalls)).toBeLessThan(0.9);
    expect(g.days).toBe(Math.ceil(g.moreCalls / 40));
  });
  it("never spends longer proving a hair's breadth than tuning would take", () => {
    expect(languageGap({ passed: 181, total: 200, bar: 90 }, 15)).toMatchObject({ days: 15 });
  });
  it("treats no test calls as not proven", () => {
    expect(languageGap({ passed: 0, total: 0, bar: 90 }, 15)).toMatchObject({ state: "below", days: 15 });
  });
});
