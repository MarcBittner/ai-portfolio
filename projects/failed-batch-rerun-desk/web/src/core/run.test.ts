import { describe, expect, it } from "vitest";
import { type State, after, compare, rerunCsv, summary } from "./flow";
import { readOthers, readRows } from "./read";
import { count, lanesAt, run } from "./run";
import { OTHERS, SAMPLE, SETUP } from "./sample";
import { endClock } from "./time";
import { triage } from "./triage";
import { row } from "./testrow";
import type { Ledger, Setup } from "./types";

const T = 6 * 3600;
const setup = (more: Partial<Setup> = {}): Setup => ({ limit: 3, spare: 0, others: [], seconds: { customer: 10, salesorder: 10, invoice: 10, itemfulfillment: 10,
  customerpayment: 10, other: 10 }, start: T, cutoff: T + 600, first: "salesorder", naive: 10, ...more });
const empty = (): Ledger => ({ have: new Map(), bad: new Set() });
const BUSY = "CONCURRENCY_LIMIT_EXCEEDED";

describe("the planned run", () => {
  it("fills the lanes and no more: 7 calls of 10 seconds in 3 lanes take 30 seconds", () => {
    const items = triage(Array.from({ length: 7 }, (_, i) => row(`A${i}`, BUSY)));
    const r = run(items, setup(), empty(), "plan", "none", true);
    expect(r.end - T - 1).toBe(30);   // the first call leaves one second after the start
    expect([count(r, "in"), r.refused, new Set(r.started.map((s) => s.lane)).size]).toEqual([7, 0, 3]);
  });
  it("sends parents first: customer, order, invoice, payment take 40 seconds even with free lanes", () => {
    const items = triage([row("P", "INVALID_KEY_OR_REF", { record: "customerpayment", parent: "I" }), row("I", "INVALID_KEY_OR_REF", { record: "invoice", parent: "S" }),
      row("S", "INVALID_KEY_OR_REF", { parent: "C" }), row("C", BUSY, { record: "customer" })]);
    const r = run(items, setup(), empty(), "plan", "none", true);
    expect(r.started.map((s) => s.key)).toEqual(["C", "S", "I", "P"]);
    expect([r.end - T - 1, count(r, "in"), r.firstDone! - T - 1]).toEqual([40, 4, 20]);
  });
  it("never has two calls open on one order, also when the order is not in the batch", () => {
    const items = triage(["1", "2", "3"].map((n) => row(`F${n}`, "RCRD_HAS_BEEN_CHANGED", { record: "itemfulfillment", parent: "SO-OLD" })));
    const plan = run(items, setup(), empty(), "plan", "none", true);
    expect([count(plan, "in"), plan.end - T - 1]).toEqual([3, 30]);
    const all = run(items, setup(), empty(), "all", "none", true);
    expect([count(all, "in"), count(all, "failed")]).toEqual([1, 2]);   // side by side, the first to finish wins
    expect([...all.code.values()]).toEqual(["RCRD_HAS_BEEN_CHANGED", "RCRD_HAS_BEEN_CHANGED"]);
  });
  it("leaves the slots of other integrations alone, also just before one starts", () => {
    const s = setup({ limit: 10, spare: 1, others: [{ name: "Store", calls: 4, seconds: 2, from: 0, to: 86400 }, { name: "Late", calls: 3, seconds: 2, from: T + 60, to: 86400 }] });
    expect([lanesAt(s, T), lanesAt(s, T + 47), lanesAt(s, T + 48), lanesAt(s, T + 60)]).toEqual([5, 5, 2, 2]);   // a call lasts up to 12 seconds
    const r = run(triage(Array.from({ length: 60 }, (_, i) => row(`A${i}`, BUSY))), s, empty(), "plan");
    expect([count(r, "in"), r.refused, r.othersRefused.Store, r.othersRefused.Late]).toEqual([60, 0, 0, 0]);
  });
  it("sends what the warehouse needs first", () => {
    const items = triage([row("P", BUSY, { record: "customerpayment", parent: "OLD" }), row("S", BUSY)]);
    expect(run(items, setup({ limit: 1 }), empty(), "plan").started[0].key).toBe("S");
    expect(run(items, setup({ limit: 1, first: "customerpayment" }), empty(), "plan").started[0].key).toBe("P");
  });
  it("ends when there is no free slot at all", () => {
    const r = run(triage([row("A", BUSY)]), setup({ limit: 0 }), empty(), "plan");
    expect(count(r, "waiting")).toBe(1);
  });
  it("sends one test call and stops when the sign-in is still broken", () => {
    const items = triage(Array.from({ length: 50 }, (_, i) => row(`A${i}`, "INVALID_LOGIN", { status: 401 })));
    const r = run(items, setup(), empty(), "plan", "signin");
    expect([r.calls, r.stopped, count(r, "waiting")]).toEqual([1, "signin", 49]);
    expect(run(items, setup(), empty(), "plan").calls).toBe(50);
  });
  it("stops at the first refused sign-in, also when no login was refused before", () => {
    const items = triage(Array.from({ length: 50 }, (_, i) => row(`A${i}`, BUSY)));
    const r = run(items, setup(), empty(), "plan", "signin");
    expect([r.calls, r.stopped, count(r, "failed"), count(r, "waiting"), count(r, "in")]).toEqual([3, "signin", 3, 47, 0]);
  });
  it("keeps the slots of other integrations after midnight, and does not count one twice there", () => {
    const D = 86400, s = setup({ limit: 10, start: D - 60, others: [{ name: "Store", calls: 4, seconds: 2, from: 0, to: D }, { name: "Night", calls: 3, seconds: 2, from: 600, to: 3600 }] });
    expect([lanesAt(s, D - 5), lanesAt(s, D + 100), lanesAt(s, D + 700), lanesAt(s, D + 4000)]).toEqual([6, 6, 3, 6]);
    const r = run(triage(Array.from({ length: 600 }, (_, i) => row(`A${i}`, BUSY))), s, empty(), "plan");
    expect([count(r, "in"), r.refused, r.othersRefused.Store, r.othersRefused.Night]).toEqual([600, 0, 0, 0]);
    expect(r.load.filter((l) => l.t > D + 10 && l.t < r.end - 5).every((l) => l.others >= 4)).toBe(true);
  });
  it("reads a cut-off early in the day as tomorrow when the run starts late in the evening", () => {
    const at = (start: number) => compare({ rows: [row("A", BUSY)], found: [], asked: [], saved: null, start, closed: [] }, setup({ cutoff: 6 * 3600 })).at.cutoff;
    expect([at(23 * 3600), at(5 * 3600), at(7 * 3600)]).toEqual([30 * 3600, 6 * 3600, 6 * 3600]);
  });
  it("does not book a record whose parent is missing, in either way of running", () => {
    const c = compare({ rows: [row("X", "INVALID_KEY_OR_REF", { parent: "NOWHERE" })], found: [], asked: [], saved: null, start: T, closed: [] }, setup());
    expect([c.all.outcome.get("X"), c.all.ledger.have.size, c.plan.calls]).toEqual(["failed", 0, 0]);
  });
  it("gives up at once when other integrations fill the account all day", () => {
    const s = setup({ limit: 100, others: [{ name: "Store", calls: 100, seconds: 0.5, from: 0, to: 86400 }] }), from = performance.now();
    expect(run(triage([row("A", BUSY)]), s, empty(), "plan").calls).toBe(0);
    expect(performance.now() - from).toBeLessThan(200);
  });
});

describe("a lost answer", () => {
  const lost = (keySent: boolean) => triage([row("P", "READ_TIMEOUT", { record: "customerpayment", keySent, amount: 250 })]);
  const saved = (): Ledger => ({ have: new Map([["P", 1]]), bad: new Set() });
  it("is booked twice by a resubmit when no external ID is sent", () => {
    const r = run(lost(false), setup(), saved(), "all");
    expect([r.outcome.get("P"), r.ledger.have.get("P"), summary(lost(false), r).twiceAmount]).toEqual(["twice", 2, 250]);
  });
  it("is refused by NetSuite when an external ID is sent", () => {
    expect(run(lost(true), setup(), saved(), "all").outcome.get("P")).toBe("exists");
  });
  it("is not touched by the plan before the lookup", () => {
    expect(run(lost(false), setup(), saved(), "plan").calls).toBe(0);
  });
});

describe("the sample night", () => {
  const all: Setup = { ...SETUP, others: readOthers(OTHERS) };
  const begin = (): State => ({ rows: readRows(SAMPLE.csv), found: [], asked: [], saved: SAMPLE.saved, start: all.start, closed: [] });
  const look = (s: State): State => {
    const ask = compare(s, all).items.filter((i) => i.action === "lookup").map((i) => i.key);
    return { ...s, asked: [...s.asked, ...ask], found: [...s.found, ...ask.filter((k) => s.saved!.includes(k))] };
  };
  it("gives the numbers the page and the README show", () => {
    const c = compare(begin(), all), bulk = summary(c.items, c.all), s = look(begin()), d = compare(s, all), plan = summary(d.items, d.plan);
    expect([c.items.length, c.items.filter((i) => i.action === "lookup").length, s.found.length]).toEqual([1100, 52, 30]);
    expect(bulk).toMatchObject({ twice: 13, twiceAmount: 17088.58, othersRefused: 1258, refused: 6513, calls: 8258 });
    expect([c.all.rounds, endClock(bulk.firstDone!), endClock(bulk.end)]).toEqual([30, "06:46", "06:52"]);
    expect(plan).toMatchObject({ in: 1047, twice: 0, othersRefused: 0, refused: 0, calls: 1047 });
    expect([endClock(plan.firstDone!), endClock(plan.end)]).toEqual(["06:16", "06:27"]);
  });
  it("books nothing twice and loses nothing, also when the line is cut and the run goes on", () => {
    let s = look(begin());
    const wanted = compare(s, all).items.filter((i) => i.action === "send" || i.action === "done").map((i) => i.key);
    const cut = compare(s, all, "cut");
    expect(cut.plan.stopped).toBe("cut");
    const s1 = summary(cut.items, cut.plan);
    expect([s1.unknown, s1.waiting]).toEqual([5, 518]);
    s = after(s, cut.items, cut.plan);
    expect(s.start - cut.plan.end).toBeGreaterThanOrEqual(600);
    s = look(s);
    const rest = compare(s, all);
    expect(count(rest.plan, "twice")).toBe(0);
    const have = rest.plan.ledger.have;
    expect(wanted.filter((k) => have.get(k) !== 1)).toEqual([]);
    s = after(s, rest.items, rest.plan);
    expect(new Set(triage(s.rows, new Set(s.found), new Set(s.asked)).map((i) => i.action))).toEqual(new Set(["person", "held"]));
  });
  it("misses the cut-off when the account allows only 12 calls", () => {
    const by = (limit: number) => compare(look(begin()), { ...all, limit }).plan.firstDone!;
    expect([by(15) <= all.cutoff, by(12) <= all.cutoff]).toEqual([true, false]);
    expect(endClock(by(12))).toBe("06:26");   // the page shows a later minute than the cut-off
  });
  it("keeps every parent before its child in the rerun list", () => {
    const d = compare(look(begin()), all), lines = rerunCsv(d.items, d.at).trim().split("\n").slice(1).map((l) => l.split(","));
    const place = new Map(lines.map((l, i) => [l[5], i]));
    expect(lines.length).toBe(d.items.filter((i) => i.action === "send").length);
    expect(lines.filter((l) => place.has(l[6]) && place.get(l[6])! > place.get(l[5])!)).toEqual([]);
  });
});
