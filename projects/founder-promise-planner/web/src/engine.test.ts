import { describe, expect, it } from "vitest";
import { addWorkdays, nextMonday, workdays } from "./dates";
import { advanceWeek, best, compare, gains, options, schedule, shortage, solve } from "./engine";
import type { Piece, Plan, Pledge, Way } from "./types";

const way = (id: string, kind: Way["kind"], days: number, more: Partial<Way> = {}): Way =>
  ({ id, kind, label: id, days, load: 0, undo: 0, undoPer: 0, ...more });
const piece = (id: string, ways: Way[], more: Partial<Piece> = {}): Piece =>
  ({ id, name: id, words: [], after: [], ways, ...more });
const FROM = "2027-01-04";
const day = (n: number) => addWorkdays(FROM, n);
const promise = (id: string, d: number, needs: Pledge["needs"], more: Partial<Pledge> = {}): Pledge =>
  ({ id, customer: id, date: day(d), worth: 52000, signed: false, needs, ...more });
// Five build days a week and no support, so one working day is one build day.
const plan = (pieces: Piece[], promises: Pledge[], until = 20, more: Partial<Plan> = {}): Plan =>
  ({ from: FROM, until: day(until), buildDays: 5, support: 0, pieces, promises, ...more });
const picks = (p: Plan) => Object.fromEntries(solve(p)!.picks.map((x) => [x.piece.id, x.way.id]));

describe("working days", () => {
  it("counts Monday to Friday, both ends included", () => {
    expect(workdays(FROM, "2027-01-04")).toBe(1);
    expect(workdays(FROM, "2027-01-08")).toBe(5);
    expect(workdays(FROM, "2027-01-10")).toBe(5);
    expect(workdays(FROM, "2027-01-11")).toBe(6);
    expect(workdays(FROM, "2027-01-01")).toBe(0);
    expect(addWorkdays(FROM, 6)).toBe("2027-01-11");
  });
});

describe("which way to build", () => {
  const a = piece("a", [way("full", "proper", 5), way("fast", "quick", 2, { undo: 4 })]);

  it("builds properly while the date allows it", () => {
    expect(solve(plan([a], [promise("X", 5, [{ piece: "a" }])]))).toMatchObject({ cost: 5 });
    expect(picks(plan([a], [promise("X", 5, [{ piece: "a" }])]))).toEqual({ a: "full" });
  });

  it("takes the shortcut when the date forces it, and counts the payback: 2 + 4", () => {
    const s = solve(plan([a], [promise("X", 4, [{ piece: "a" }])]))!;
    expect(s.picks[0].way.id).toBe("fast");
    expect(s.cost).toBe(6);
  });

  it("refuses a shortcut that cannot be paid back in the window: 2 + 4 > 5", () => {
    expect(solve(plan([a], [promise("X", 4, [{ piece: "a" }])], 5))).toBeNull();
  });

  it("keeps a cheap way that never needs replacing", () => {
    const b = piece("b", [way("own", "proper", 3), way("rent", "quick", 1)]);
    expect(picks(plan([b], [promise("X", 10, [{ piece: "b" }])]))).toEqual({ b: "rent" });
  });

  it("counts hand work for each customer from the day after delivery", () => {
    // 2 days a week = 0.4 a day. X from day 5, Y from day 10, until day 20: 15*0.4 + 10*0.4 = 10. Plus 3 to undo.
    const h = piece("h", [way("full", "proper", 9), way("byhand", "hand", 0, { load: 2, undo: 1, undoPer: 1 })]);
    const s = solve(plan([h], [promise("X", 5, [{ piece: "h" }]), promise("Y", 10, [{ piece: "h" }])]))!;
    expect(s.picks[0].way.id).toBe("byhand");
    expect(s.cost).toBeCloseTo(13);
  });

  it("refuses hand work that would fill more than the week", () => {
    // Three customers at 2 days a week is 6 days in a 5 day week, although the total up to day 11 would fit.
    const h = piece("h", [way("full", "proper", 9), way("byhand", "hand", 0, { load: 2 })]);
    const p = plan([h], ["X", "Y", "Z"].map((c) => promise(c, 5, [{ piece: "h" }])), 11);
    expect(solve(p)).toBeNull();
    expect(shortage(p)).toMatchObject({ kind: "hands", date: day(5), needed: 6, available: 5 });
  });

  it("never takes a one-way door by itself, only when the reader fixes it", () => {
    const d = piece("d", [way("keep", "proper", 5), way("lose", "quick", 1, { oneWay: "gone" })]);
    expect(solve(plan([d], [promise("X", 4, [{ piece: "d" }])]))).toBeNull();
    expect(picks(plan([{ ...d, pinned: "lose" }], [promise("X", 4, [{ piece: "d" }])]))).toEqual({ d: "lose" });
  });

  it("brings in what a piece rests on, by the same date", () => {
    const base = piece("base", [way("full", "proper", 3)]);
    const top = piece("top", [way("full", "proper", 2)], { after: ["base"] });
    const p = plan([top, base], [promise("X", 5, [{ piece: "top" }])]);
    expect(schedule(p, solve(p)!).map((b) => [b.piece.id, b.start, b.finish])).toEqual([["base", 0, 3], ["top", 3, 5]]);
    expect(solve({ ...p, promises: [promise("X", 4, [{ piece: "top" }])] })).toBeNull();
  });

  it("uses a shortcut for the first customer and replaces it before one who accepts only the proper way", () => {
    const p = plan([a], [promise("X", 2, [{ piece: "a" }]), promise("Y", 6, [{ piece: "a", strict: true }])]);
    const s = solve(p)!;
    expect(schedule(p, s).map((b) => [b.kind, b.finish])).toEqual([["quick", 2], ["payback", 6]]);
    expect(solve({ ...p, promises: [p.promises[0], promise("Y", 5, [{ piece: "a", strict: true }])] })).toBeNull();
  });
});

describe("a customer who accepts only the proper way", () => {
  const two = (p: Piece) => plan([p], [promise("X", 2, [{ piece: "a" }]), promise("Y", 9, [{ piece: "a", strict: true }])]);

  it("is not satisfied by a way that was good enough for the others: 1 + 5 to build it properly", () => {
    const s = solve(two(piece("a", [way("full", "proper", 5), way("rent", "quick", 1)])))!;
    expect(s.cost).toBe(6);
    expect(s.picks[0]).toMatchObject({ payback: 5, paybackDue: 9 });
  });

  it("cannot be served through a one-way door, even one already taken", () => {
    const a = piece("a", [way("full", "proper", 5), way("lose", "quick", 1, { oneWay: "gone" })]);
    expect(shortage(two({ ...a, pinned: "lose" }))).toMatchObject({ kind: "blocked", date: day(9), customers: ["Y"] });
    expect(shortage(two({ ...a, done: "lose" }))).toMatchObject({ kind: "blocked", customers: ["Y"] });
  });
});

describe("a promise too many", () => {
  const a = piece("a", [way("full", "proper", 5)]);
  const b = piece("b", [way("full", "proper", 5)]);
  const p = plan([a, b], [
    promise("X", 8, [{ piece: "a" }], { signed: true, worth: 10000 }),
    promise("Y", 8, [{ piece: "b" }], { worth: 104000 }),
  ]);

  it("says which date breaks and by how much: 10 days of work, 8 days of time", () => {
    expect(solve(p)).toBeNull();
    expect(shortage(p)).toMatchObject({ kind: "time", date: day(8), needed: 10, available: 8 });
  });

  it("keeps the signed promise even when the other is worth more", () => {
    expect(best(p)!.kept.map((x) => x.id)).toEqual(["X"]);
  });

  it("offers the earliest honest date, its price, and the hands it would take", () => {
    const o = options(p);
    const move = o.find((x) => x.kind === "move" && x.promise === "Y")!;
    // Two working days late: 104000 / 52 weeks * 0.4 week = 800.
    expect(move.date).toBe(day(10));
    expect(move.price).toBeCloseTo(800);
    expect(o[0]).toBe(move);
    // 10 days of work in 8 working days is 6.25 a week.
    expect(o.find((x) => x.kind === "hands")!.buildDays).toBe(6.25);
    for (const x of o) expect(solve(x.plan), x.kind).not.toBeNull();
    const signed = o.find((x) => x.kind === "move" && x.promise === "X")!;
    expect(o.indexOf(signed)).toBeGreaterThan(o.indexOf(move));
  });

  it("offers one part later when that alone is enough", () => {
    const q = plan([a, b], [promise("Y", 8, [{ piece: "a" }, { piece: "b" }])]);
    const part = options(q).filter((x) => x.kind === "part");
    expect(part.map((x) => [x.piece, x.date])).toEqual([["a", day(10)], ["b", day(10)]]);
  });

  it("names a one-way door that would make it fit, last and with the reason", () => {
    const d = piece("d", [way("keep", "proper", 5), way("lose", "quick", 1, { oneWay: "gone for good" })]);
    const o = options(plan([d], [promise("X", 4, [{ piece: "d" }])]));
    expect(o.at(-1)).toMatchObject({ kind: "door", warning: "gone for good" });
    expect(o[0].kind).not.toBe("door");
  });

  it("re-dates several promises when moving one is not enough", () => {
    const c = piece("c", [way("full", "proper", 5)]);
    const three = plan([a, b, c], [
      promise("X", 5, [{ piece: "a" }], { signed: true }),
      promise("Y", 5, [{ piece: "b" }], { worth: 9000 }),
      promise("Z", 5, [{ piece: "c" }], { worth: 8000 }),
    ]);
    const o = options(three).find((x) => x.kind === "several")!;
    expect(o.plan.promises.map((x) => x.date)).toEqual([day(5), day(10), day(15)]);
  });
});

describe("why this way", () => {
  it("prices the way not taken, or names the date it breaks", () => {
    const a = piece("a", [way("full", "proper", 5), way("fast", "quick", 2, { undo: 4 })]);
    const roomy = plan([a], [promise("X", 9, [{ piece: "a" }])]);
    expect(compare(roomy, "a", "fast")).toEqual({ extra: 1 });
    const tight = plan([a], [promise("X", 4, [{ piece: "a" }])]);
    expect(compare(tight, "a", "full")).toMatchObject({ breaks: day(4) });
  });
});

describe("why an answer fits", () => {
  it("names the piece that is built another way once its date is later", () => {
    // By day 3 only the hand way fits: 1 to build, 5 to replace, 6 in 5 days. By day 4 the proper way fits: 4.
    const a = piece("a", [way("full", "proper", 4), way("byhand", "hand", 1, { undo: 5 })]);
    const p = plan([a], [promise("X", 3, [{ piece: "a" }])], 5);
    const o = options(p).find((x) => x.kind === "move")!;
    expect(o.date).toBe(day(4));
    expect(gains(p, o.plan)).toMatchObject({ before: 6, after: 4, swaps: [{ from: { id: "byhand" }, to: { id: "full" } }] });
  });

  it("says nothing when a customer date itself cannot be met", () => {
    const a = piece("a", [way("full", "proper", 4)]);
    const p = plan([a], [promise("X", 3, [{ piece: "a" }])], 10);
    expect(gains(p, options(p)[0].plan)).toBeNull();
  });
});

describe("a week goes by", () => {
  it("starts on the first working day when the plan starts on a weekend", () => {
    expect(nextMonday("2027-01-09")).toBe("2027-01-18");
    expect(nextMonday("2027-01-06")).toBe("2027-01-11");
  });

  it("marks finished work done, keeps the rest of started work, and leaves the finish date alone", () => {
    const a = piece("a", [way("full", "proper", 3)]);
    const b = piece("b", [way("full", "proper", 6), way("fast", "quick", 5, { undo: 5 })]);
    const p = plan([a, b], [promise("X", 3, [{ piece: "a" }]), promise("Y", 9, [{ piece: "b" }])]);
    const next = advanceWeek(p, schedule(p, solve(p)!));
    expect(next.from).toBe("2027-01-11");
    expect(next.pieces[0].done).toBe("full");
    expect(next.pieces[1]).toMatchObject({ pinned: "full" });
    expect(next.pieces[1].ways[0].days).toBe(4);
    const bars = schedule(next, solve(next)!);
    expect(bars.map((x) => [x.piece.id, x.finish])).toEqual([["b", 4]]);
  });

  it("does not ask for a payback twice", () => {
    const a = piece("a", [way("full", "proper", 9), way("fast", "quick", 2, { undo: 6 })]);
    const p = plan([a], [promise("X", 2, [{ piece: "a" }])]);
    const one = advanceWeek(p, schedule(p, solve(p)!));
    expect(one.pieces[0]).toMatchObject({ done: "fast", paid: 3 });
    const two = advanceWeek(one, schedule(one, solve(one)!));
    expect(two.pieces[0].done).toBe("full");
    expect(schedule(two, solve(two)!)).toEqual([]);
  });
});
