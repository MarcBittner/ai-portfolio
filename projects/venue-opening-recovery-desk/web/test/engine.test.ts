import { describe, expect, it } from "vitest";
import { approve, current, fits, roomReady, slack, solve as search } from "../src/engine";
import { RULES } from "../src/sample";
import type { Kit, Program, Venue } from "../src/types";

// Small programs worked out by hand. Day 0 is the planning date.
// Motion room: rack days 0-2, seats from day 3 (8 days), effects from day 11 (3), commissioning 6 = 20 days.
const early = -100;
const v = (id: string, over: Partial<Venue> = {}): Venue => ({
  id, name: id, pilot: false, film: "Film", target: 30, power: "208", seats: 100, screen: 0,
  needs: ["rack", "seats", "effects"], room: 0, impact: early, singleLine: early, network: early, manuals: early,
  missLoss: 100_000, dayLoss: 1_000, crew: "A", visit: 1, shift: false, hold: false, ...over,
});
const k = (id: string, kind: Kit["kind"], venue: string, over: Partial<Kit> = {}): Kit => ({
  id, kind, venue, power: "208", size: 100, state: "stock", date: 0, air: false, added: 0, ...over,
});
const full = (venue: string, seat: Partial<Kit> = {}): Kit[] => [
  k(`R-${venue}`, "rack", venue), k(`S-${venue}`, "seats", venue, seat), k(`E-${venue}`, "effects", venue),
];
const prog = (venues: Venue[], kits: Kit[], over: Partial<Program> = {}): Program => ({
  today: 0, venues, kits, crews: [{ id: "A", free: 0, fee: 0 }, { id: "B", free: 0, fee: 0 }],
  rules: structuredClone(RULES), levers: { move: true, air: true, crews: true, shift: true, hire: true },
  limit: null, committed: 0, ...over,
});
const solve = (p: Program) => { const s = search(p); if (!s) throw new Error("no plan"); return s; };
const visit = (p: { visits: { venue: string }[] }, id: string) => p.visits.find((x) => x.venue === id) as never as
  { start: number; open: number; late: number; loss: number; crew: string; kits: Record<string, string> };

describe("when a room can start", () => {
  it("does not believe a room date the drawings make impossible", () => {
    // Partner says day 5. The single line goes out on day 3 and needs 21 days of electrical work: day 24.
    expect(roomReady(v("X", { room: 5, singleLine: 3 }), RULES)).toBe(24);
    expect(roomReady(v("X", { room: 30, singleLine: 3 }), RULES)).toBe(30);
  });

  it("sends the crew on the first day it can work straight through", () => {
    // Seats land on day 14 and are needed on install day 3, so the crew starts on day 11 and opens on day 31.
    const c = current(prog([v("X")], full("X", { date: 14 })));
    expect(visit(c, "X")).toMatchObject({ start: 11, open: 31, late: 1, loss: 101_000 });
  });

  it("makes the second room on a crew wait for the first plus travel", () => {
    const c = current(prog([v("X"), v("Y", { visit: 2, target: 60 })], [...full("X"), ...full("Y")]));
    expect(visit(c, "Y")).toMatchObject({ start: 22, open: 42, late: 0 });
  });

  it("holds the opening until the manuals are issued", () => {
    expect(visit(current(prog([v("X", { manuals: 33 })], full("X"))), "X")).toMatchObject({ start: 0, open: 33, late: 3 });
  });
});

describe("which kit may go where", () => {
  it("needs the same power and at least the size of the room", () => {
    const room = v("X", { seats: 120, power: "208" });
    expect(fits(k("S", "seats", "Y", { size: 120 }), room)).toBe(true);
    expect(fits(k("S", "seats", "Y", { size: 119 }), room)).toBe(false);
    expect(fits(k("S", "seats", "Y", { size: 200, power: "380" }), room)).toBe(false);
  });
  it("keeps a rack with the room it was built for", () => {
    expect(fits(k("R", "rack", "Y"), v("X"))).toBe(false);
    expect(fits(k("R", "rack", "X"), v("X"))).toBe(true);
  });
});

describe("the cheapest recovery", () => {
  it("swaps two sets when that saves the opening for less than air freight", () => {
    // X has no seats until day 40 by sea (test passed on day 10), film on day 30. Y has seats now and film on day 80.
    // Swap: 2 moves x 12k = 24k, X gets seats on day 3 and starts on day 0. Air: 88k, day 17, start 14, open 34, still late.
    const p = prog([v("X"), v("Y", { crew: "B", target: 80 })], [...full("X", { state: "factory", date: 10 }), ...full("Y")]);
    expect(visit(current(p), "X")).toMatchObject({ start: 37, open: 57, late: 27, loss: 127_000 });
    const s = solve(p);
    expect(s).toMatchObject({ spend: 24_000, loss: 0, total: 24_000, proven: true });
    expect(visit(s, "X").kits.seats).toBe("S-Y");
    expect(visit(s, "Y")).toMatchObject({ start: 40, open: 60, late: 0 });
  });

  it("uses air freight when no other set fits", () => {
    // Test passed on day 5, air lands day 12, start 9, opens day 29.
    const s = solve(prog([v("X")], full("X", { state: "factory", date: 5 })));
    expect(s.actions.map((a) => a.id)).toEqual(["air:S-X"]);
    expect(s).toMatchObject({ spend: 88_000, loss: 0 });
  });

  it("spends nothing on a date that is lost anyway", () => {
    // Test on day 30: by air it opens on day 54 (100k + 24k), by sea on day 77 (100k + 47k). 23k saved is less than 88k.
    const s = solve(prog([v("X")], full("X", { state: "factory", date: 30 })));
    expect(s).toMatchObject({ actions: [], spend: 0, loss: 147_000 });
  });

  it("gives the only crew to the room that loses more, whatever the order was", () => {
    // One crew, both films on day 30. The first opens on day 20, the second on day 42: 12 days late.
    const one = [{ id: "A", free: 0, fee: 0 }];
    const p = prog([v("X"), v("Y", { visit: 2, missLoss: 300_000 })], [...full("X"), ...full("Y")], { crews: one });
    expect(current(p).loss).toBe(312_000);
    const s = solve(p);
    expect(visit(s, "Y").late).toBe(0);
    expect(s.total).toBe(112_000);
  });

  it("pays for the extra crew only when it saves more than its fee", () => {
    const crews = [{ id: "A", free: 0, fee: 0 }, { id: "HQ", free: 5, fee: 95_000 }];
    const p = prog([v("X"), v("Y", { visit: 2 })], [...full("X"), ...full("Y")], { crews });
    // Loss without it 112k; with it 95k + 6k to rebook = 101k.
    expect(solve(p)).toMatchObject({ total: 101_000, loss: 0 });
    crews[1].fee = 110_000;
    expect(solve(p)).toMatchObject({ total: 112_000, spend: 0 });
  });

  it("uses night commissioning for the last three days", () => {
    // Seats on day 16: start 13, open 33, 3 late. Nights bring it to day 30.
    const s = solve(prog([v("X")], full("X", { date: 16 })));
    expect(s.actions.map((a) => a.id)).toEqual(["shift:X"]);
    expect(visit(s, "X").open).toBe(30);
  });
});

describe("plans of equal cost", () => {
  it("takes the one that asks for fewer changes", () => {
    // 6k a day late for one day equals the 6k of a crew change that would avoid nothing else.
    // X blocks Y on crew A: Y opens on day 42, one day late. Crew B is free and costs 6k to rebook.
    const p = prog([v("X"), v("Y", { visit: 2, target: 41, missLoss: 0, dayLoss: 6_000 })], [...full("X"), ...full("Y")]);
    expect(solve(p)).toMatchObject({ actions: [], total: 6_000 });
  });
});

describe("the limits the leader sets", () => {
  const p = () => prog([v("X"), v("Y", { crew: "B", target: 55 })], [...full("X", { state: "factory", date: 10 }), ...full("Y")]);
  it("never spends more than the limit", () => {
    expect(solve({ ...p(), limit: 20_000 }).spend).toBeLessThanOrEqual(20_000);
  });
  it("opens a held room on its date, whatever the other rooms lose", () => {
    // Free to choose, Y is sacrificed: it gets the late set and opens on day 60, 5 days after its film.
    const small = () => { const q = p(); q.venues[1].missLoss = 10_000; return q; };
    expect(visit(solve(small()), "Y").late).toBe(5);
    const q = small();
    q.venues[1].hold = true;
    expect(visit(solve(q), "Y").late).toBe(0);
  });
  it("says so when no plan can keep a held date", () => {
    // Test on day 30, air 7, start on day 34, open on day 54, or 51 with nights. Day 30 is out of reach.
    const q = prog([v("X", { hold: true })], full("X", { state: "factory", date: 30 }));
    expect(search(q)).toBeNull();
    q.venues[0].target = 51;
    expect(solve(q)).toMatchObject({ spend: 112_000, loss: 0 });
  });
  it("uses no lever that is switched off", () => {
    const off = { move: false, air: false, crews: false, shift: false, hire: false };
    expect(solve({ ...p(), levers: off })).toMatchObject({ actions: [], total: current(p()).total });
  });
});

describe("after approval", () => {
  it("keeps what was decided, does not charge it twice, and recovers from a second failure", () => {
    const p = prog([v("X"), v("Y", { crew: "B", target: 80 })], [...full("X", { state: "factory", date: 10 }), ...full("Y")]);
    const s = solve(p);
    const q = approve(p, s);
    expect(q.committed).toBe(24_000);
    expect(current(q)).toMatchObject({ spend: 0, loss: 0 });
    expect(current(q).visits.map((x) => [x.venue, x.start, x.open])).toEqual(s.visits.map((x) => [x.venue, x.start, x.open]));
    // The retest fails and moves from day 10 to day 35: sea lands on 35 + 30 + 3 = 68, opens day 85, 5 late.
    q.kits.find((x) => x.id === "S-X")!.date = 35;
    expect(visit(current(q), "Y")).toMatchObject({ open: 85, late: 5 });
    // Nights bring it to day 82, still late. Air (88k) lands on day 45 and beats a loss of 105k.
    expect(solve(q)).toMatchObject({ total: 88_000, loss: 0 });
  });
});

describe("the watch list", () => {
  it("says how many days a date can slip and what the next day costs", () => {
    // Seats on day 10: start 7, open 27. Three days of room before the film on day 30, then 100k + 1k.
    const p = prog([v("X")], full("X", { date: 10 }));
    const w = slack(p, current(p)).find((x) => x.what.includes("S-X"))!;
    expect(w).toMatchObject({ days: 3, cost: 101_000, hits: ["X"] });
  });
});
