import { describe, expect, it } from "vitest";
import { hours, orders, parseWorld, review } from "./io";
import { NEWS, sample } from "./sample";

const rows = (w = sample()) => Object.fromEntries(review(w).map((r) => [r.id, r]));
const news = (id: string) => NEWS.find((n) => n.id === id)!.apply(sample());

describe("the sample week", () => {
  it("lets two visits through as planned and stops three", () => {
    const r = rows();
    expect(Object.fromEntries(Object.entries(r).map(([k, v]) => [k, v.verdict]))).toEqual({ v1: "change", v2: "change", v3: "go", v4: "change", v5: "go", payload: "go", tracker: "change", valves: "go" });
    expect(r.v1.found.map((f) => [f.kind, f.glass, f.people])).toEqual([["sees", "W1", ["jonas"]]]);
    expect(r.v2.found.map((f) => [f.kind, f.door, f.item])).toEqual([["reaches", "D14", "tracker"]]);
    expect(r.tracker.found.map((f) => f.door)).toEqual(["D14"]);
  });
  it("offers the blind for the review, and names the shut door for the other way", () => {
    const { ways, failed } = rows().v1;
    expect(ways[0]).toMatchObject({ kind: "blind", hours: 0.25 });
    expect(failed.find((f) => f.kind === "route")!.why).toBe("Door D16 is shut until Fri 08:00.");
  });
  it("turns to the other way in when that door is ready early", () => {
    expect(rows(news("ready")).v1.ways[0]).toMatchObject({ kind: "route", hours: 0, text: "Walk them through the meeting room instead of the south corridor" });
  });
  it("opens the hall to the week when the reader at D4 fails", () => {
    const r = rows(news("fails"));
    expect(r.payload.verdict).toBe("change");
    expect(r.payload.found[0]).toMatchObject({ door: "D4", from: 56, to: 104 });
    expect(r.payload.ways.map((x) => [x.kind, x.hours])).toEqual([["move", 4], ["guard", 48], ["hold", 80]]);
  });
  it("puts the electricians in sight of the payload when it comes a day early", () => {
    expect(rows(news("early")).v2.found.map((f) => f.kind)).toContain("sees");
  });
  it("can be cleared to the last line by taking the first way each time, and then writes clean orders", () => {
    let w = sample();
    for (let n = 0; n < 12; n++) { const r = review(w).find((x) => x.verdict !== "go"); if (!r) break; expect(r.ways.length).toBeGreaterThan(0); w = r.ways[0].world; }
    expect(review(w).every((r) => r.verdict === "go")).toBe(true);
    expect(orders(w, review(w))).not.toMatch(/STOP|DO NOT|undefined/);
    expect(orders(sample(), review(sample()))).toMatch(/STOP: Avionics review/);
  });
});

it("writes a quarter of an hour as minutes", () => expect([hours(0.25), hours(1), hours(48)]).toEqual(["15 minutes", "1 hour", "48 hours"]));

describe("a plan file", () => {
  it("survives a round trip", () => expect(parseWorld(JSON.stringify(sample()))).toEqual(sample()));
  const broken = (f: (w: any) => void) => { const w = JSON.parse(JSON.stringify(sample())); f(w); return JSON.stringify(w); };
  it.each([
    ["", /empty/], ["{", /not a plan file/], ["[]", /must be an object/], ["{}", /rooms: this list is missing/],
    [broken((w) => { w.doors[3].b = "attic"; }), /doors, entry 4 \(D4\): there is no room "attic"/],
    [broken((w) => { w.visits[0].to = w.visits[0].from; }), /visits, entry 1 \(v1\): "to" must be later/],
    [broken((w) => { w.people[1].id = "dana"; }), /the id "dana" is there twice/],
    [broken((w) => { w.visits[0].who = ["ghost"]; }), /no person "ghost"/],
    [broken((w) => { w.items[0].law = "Swiss"; }), /"law" must be ITAR or EAR/],
    [broken((w) => { w.doors[0].liveFrom = "now"; }), /"liveFrom" must be a whole number/],
  ])("names the entry it cannot read", (text, message) => expect(() => parseWorld(text as string)).toThrow(message as RegExp));
  it("stays quick at the size limit", () => {
    const w = sample(), start = performance.now();
    w.visits = Array.from({ length: 20 }, (_, i) => ({ ...w.visits[i % 2 ? 3 : 0], id: `x${i}`, name: `Visit ${i}` }));
    review(w);
    expect(performance.now() - start).toBeLessThan(1500);
  });
});
