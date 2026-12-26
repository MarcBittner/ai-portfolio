import { describe, expect, it } from "vitest";
import { at, checkItem, checkVisit, cleared, fixesForItem, fixesForVisit, routeOf } from "./engine";
import type { Item, Person, Visit, World } from "./engine";

const US: Person = { id: "us", name: "Uma", us: true, checked: true, countries: ["United States"] };
const DE: Person = { id: "de", name: "Dirk", us: false, checked: true, countries: ["Germany"] };
/** Now a German citizen, once a Turkish one. */
const DT: Person = { id: "dt", name: "Deniz", us: false, checked: true, countries: ["Turkey", "Germany"] };
const RF: Person = { id: "rf", name: "Rita", us: false, checked: true, countries: ["Russia", "France"] };
const XX: Person = { id: "xx", name: "Xan", us: false, checked: false, countries: [] };
const itar: Item = { id: "sat", name: "Payload", law: "ITAR", category: "XV", room: "hall", from: at(2, 8), to: at(4, 18), crew: 4, canCover: true, covered: [] };
const ear: Item = { ...itar, id: "trk", name: "Tracker", law: "EAR", category: "9A515" };

/** lobby -d1- corridor -d2- office; corridor -d3- hall with glass g1; lobby -d4- office is shut until Friday. */
const world = (more: Partial<World> = {}): World => ({
  rooms: [["lobby", "public"], ["corridor", "staff"], ["office", "staff"], ["hall", "controlled"]].map(([id, zone]) => ({ id, name: id, zone: zone as "staff", x: 0, y: 0, w: 1, h: 1 })),
  doors: [{ id: "d1", a: "lobby", b: "corridor", liveFrom: 0, before: "open", guards: [], x: 0, y: 0 }, { id: "d2", a: "corridor", b: "office", liveFrom: 0, before: "open", guards: [], x: 0, y: 0 },
    { id: "d3", a: "corridor", b: "hall", liveFrom: 0, before: "open", guards: [], x: 0, y: 0 }, { id: "d4", a: "lobby", b: "office", liveFrom: at(4, 8), before: "shut", guards: [], x: 0, y: 0 }],
  glass: [{ id: "g1", a: "corridor", b: "hall", blind: true, down: [], x: 0, y: 0 }],
  people: [US, DE, DT, RF, XX], items: [itar], visits: [], denied: ["Russia", "China"],
  licences: [{ id: "A1", law: "ITAR", category: "XV", countries: ["Germany"], until: at(4, 18) }], ...more,
});
const visit = (who: string[], more: Partial<Visit> = {}): Visit => ({ id: "v", name: "Visit", who, entrance: "lobby", dest: "office", from: at(3, 10), to: at(3, 12), escort: "us", avoid: [], ...more });
const add = (w: World, v: Visit) => ({ ...w, visits: [v] });
const kinds = (w: World, v: Visit) => checkVisit(add(w, v), v).map((f) => f.kind);

describe("who may see what", () => {
  it("lets a U.S. person see everything", () => expect(cleared(world(), US, itar, at(3, 10)).ok).toBe(true));
  it("counts each citizenship ever held for ITAR, and only the latest for EAR", () => {
    const w = world({ licences: [{ id: "A1", law: "ITAR", category: "XV", countries: ["Germany"], until: at(4, 18) }, { id: "B1", law: "EAR", category: "9A515", countries: ["Germany"], until: at(4, 18) }] });
    expect(cleared(w, DE, itar, at(3, 10)).ok).toBe(true);
    expect(cleared(w, DT, itar, at(3, 10))).toMatchObject({ ok: false, why: expect.stringContaining("Turkey") });
    expect(cleared(w, DT, ear, at(3, 10)).ok).toBe(true);
  });
  it("lets no licence cover a country under a policy of denial", () => {
    const w = world({ licences: [{ id: "A1", law: "ITAR", category: "XV", countries: ["Russia", "France"], until: at(4, 18) }] });
    expect(cleared(w, RF, itar, at(3, 10))).toMatchObject({ ok: false, never: true });
  });
  it("does not accept a licence for another category or one that has run out", () => {
    expect(cleared(world(), DE, { ...itar, category: "IV" }, at(3, 10)).ok).toBe(false);
    expect(cleared(world({ licences: [{ id: "A1", law: "ITAR", category: "XV", countries: ["Germany"], until: at(3, 9) }] }), DE, itar, at(3, 10)).ok).toBe(false);
  });
  it("treats a person whose status was not checked as not cleared", () => expect(cleared(world(), XX, itar, at(3, 10))).toMatchObject({ ok: false, unchecked: true }));
  it("asks nothing for hardware that needs no licence", () => expect(cleared(world(), DT, { ...ear, category: "EAR99" }, at(3, 10)).ok).toBe(true));
});

describe("a visit", () => {
  it("takes the shortest way that is not shut", () => {
    expect(routeOf(world(), visit(["de"]))!.rooms).toEqual(["lobby", "corridor", "office"]);
    expect(routeOf(world(), visit(["de"], { from: at(4, 10), to: at(4, 12) }))!.rooms).toEqual(["lobby", "office"]);
  });
  it("finds hardware behind glass on the way, for the one person who is not cleared", () => {
    const f = checkVisit(world(), visit(["us", "de", "dt"]));
    expect(f).toHaveLength(1);
    expect(f[0]).toMatchObject({ kind: "sees", item: "sat", glass: "g1", people: ["dt"] });
  });
  it("is clear before the hardware arrives and in the hour after it leaves", () => {
    expect(kinds(world(), visit(["dt"], { from: at(2, 6), to: at(2, 8) }))).toEqual([]);
    expect(kinds(world(), visit(["dt"], { from: at(2, 7), to: at(2, 9) }))).toEqual(["sees"]);
  });
  it("is clear with the blind down for the whole visit, not for half of it", () => {
    const w = (to: number) => world({ glass: [{ ...world().glass[0], down: [{ from: at(3, 10), to }] }] });
    expect(kinds(w(at(3, 12)), visit(["dt"]))).toEqual([]);
    expect(kinds(w(at(3, 11)), visit(["dt"]))).toEqual(["sees"]);
  });
  it("finds a room that an unescorted visitor can walk into, covered hardware or not", () => {
    const w = world({ doors: world().doors.map((d) => (d.id === "d3" ? { ...d, liveFrom: at(4, 8) } : d)), items: [{ ...itar, covered: [{ from: 0, to: at(4, 18) }] }] });
    expect(kinds(w, visit(["dt"]))).toEqual([]);
    expect(checkVisit(w, visit(["dt"], { escort: null }))[0]).toMatchObject({ kind: "reaches", door: "d3" });
    const guarded = { ...w, doors: w.doors.map((d) => (d.id === "d3" ? { ...d, guards: [{ from: at(3, 8), to: at(3, 18) }] } : d)) };
    expect(kinds(guarded, visit(["dt"], { escort: null }))).toEqual([]);
  });
  it("wants an escort who is a U.S. person, free, and not alone with more than five", () => {
    expect(kinds(world({ items: [] }), visit(["dt"], { escort: "de" }))).toEqual(["escort"]);
    const v = visit(["dt"]), w = world({ items: [], visits: [v, visit(["de"], { id: "v2", from: at(3, 11), to: at(3, 13) })] });
    expect(checkVisit(w, v).map((f) => f.kind)).toEqual(["escort"]);
    const many = Array.from({ length: 6 }, (_, i) => ({ ...DE, id: `m${i}` }));
    expect(checkVisit(world({ items: [], people: [US, ...many] }), visit(many.map((m) => m.id))).map((f) => f.kind)).toEqual(["escort"]);
  });
  it("says so when every way in is shut", () => {
    const w = world({ doors: world().doors.map((d) => ({ ...d, liveFrom: null, before: "shut" as const })) });
    expect(kinds(w, visit(["us"]))).toEqual(["noroute"]);
  });
});

describe("ways out, each tested on the whole week", () => {
  it("offers the blind first, prices the cover by the crew it stops, and names the shut door", () => {
    const v = visit(["de", "dt"]), r = fixesForVisit(add(world(), v), v);
    expect(r.ways[0]).toMatchObject({ kind: "blind", hours: 0.25 });
    expect(r.ways.find((x) => x.kind === "cover")).toMatchObject({ hours: 8 }); // crew of 4 for 2 hours
    expect(r.failed.find((x) => x.kind === "route")!.why).toContain("d4");
    for (const x of r.ways) expect(checkVisit(x.world, x.world.visits[0])).toEqual([]);
  });
  it("uses the other way in once it is open", () => {
    const v = visit(["dt"]), w = world({ doors: world().doors.map((d) => (d.id === "d4" ? { ...d, liveFrom: at(3, 8) } : d.id === "d2" ? d : d)) });
    const far = { ...v, avoid: [] };
    expect(routeOf(add(w, far), far)!.rooms).toEqual(["lobby", "office"]);
  });
  it("combines two steps when no single step is enough", () => {
    // Rita sits in the hall itself; elsewhere the glass still shows the payload.
    const v = visit(["rf"], { dest: "hall" }), w = add(world({ items: [{ ...itar, canCover: false, from: 0, to: at(5, 0) }], doors: world().doors.map((d) => (d.id === "d4" ? { ...d, liveFrom: null } : d)) }), v);
    const r = fixesForVisit(w, v);
    expect(r.ways.length).toBeGreaterThan(0);
    expect(r.ways.every((x) => x.steps === 2)).toBe(true);
  });
  it("never offers a step that breaks another visit", () => {
    const v = visit(["dt"], { escort: null }), other = visit(["de"], { id: "o", dest: "corridor", escort: "us" });
    const w = world({ doors: world().doors.map((d) => (d.id === "d3" ? { ...d, liveFrom: null } : d)), glass: [], visits: [v, other], licences: [{ id: "A1", law: "ITAR", category: "XV", countries: ["Germany"], until: at(4, 18) }] });
    const r = fixesForVisit(w, v);
    expect(r.ways.some((x) => x.kind === "escort")).toBe(false); // Uma is with the other visit
    for (const x of r.ways) expect(x.world.visits.flatMap((y) => checkVisit(x.world, y))).toEqual([]);
  });
});

describe("hardware needs a closed room", () => {
  const open = world({ doors: world().doors.map((d) => (d.id === "d3" ? { ...d, liveFrom: at(3, 8) } : d)) });
  it("finds the door without a working reader, and the hours it stays open", () => {
    expect(checkItem(world(), itar)).toEqual([]);
    expect(checkItem(open, itar)[0]).toMatchObject({ kind: "open", door: "d3", from: at(2, 8), to: at(3, 8) });
  });
  it("counts a guard only when the guard covers all of it", () => {
    const g = (to: number) => ({ ...open, doors: open.doors.map((d) => (d.id === "d3" ? { ...d, guards: [{ from: at(2, 8), to }] } : d)) });
    expect(checkItem(g(at(3, 8)), itar)).toEqual([]);
    expect(checkItem(g(at(3, 7)), itar)).toHaveLength(1);
  });
  it("prices a guard day and night, and a later arrival by the crew that waits", () => {
    const { ways } = fixesForItem(open, itar);
    expect(ways.find((x) => x.kind === "guard")).toMatchObject({ hours: 24 });
    expect(ways.find((x) => x.kind === "hold")).toMatchObject({ hours: 40 }); // 4 people, one working day of 10 hours
  });
  it("flags a room that is not controlled at all", () => expect(checkItem(world(), { ...itar, room: "office" })[0].kind).toBe("zone"));
});

describe("gaps a guard would walk through", () => {
  /** The hall opens into a second controlled room, whose own door to the corridor has no reader. */
  const chain = (inner: number | null) => world({
    rooms: [...world().rooms, { id: "chamber", name: "Chamber", zone: "controlled", x: 0, y: 0, w: 1, h: 1 }],
    doors: [...world().doors, { id: "d5", a: "hall", b: "chamber", liveFrom: inner, before: "open", guards: [], x: 0, y: 0 }, { id: "d6", a: "corridor", b: "chamber", liveFrom: null, before: "open", guards: [], x: 0, y: 0 }],
  });
  it("finds the unlocked way in through a second controlled room", () => {
    expect(checkItem(chain(null), itar)).toMatchObject([{ kind: "open", door: "d6", from: at(2, 8), to: at(4, 18) }]);
    expect(checkItem(chain(at(3, 8)), itar)).toMatchObject([{ door: "d6", to: at(3, 8) }]); // locked from then on
    expect(checkItem(chain(0), itar)).toEqual([]);
    const guard = fixesForItem(chain(at(3, 8)), itar).ways.find((x) => x.kind === "guard")!;
    expect(guard.hours).toBe(24);
    expect(checkItem(guard.world, guard.world.items[0])).toEqual([]);
  });
  it("does not let somebody escort who is a guest on another visit at that hour", () => {
    const v = visit(["de"]), w = world({ items: [], visits: [v, visit(["us"], { id: "v2", escort: null })] });
    expect(checkVisit(w, v).map((f) => f.kind)).toEqual(["escort"]);
  });
  it("reads a country the same in small letters", () => {
    const w = world({ licences: [{ id: "A1", law: "ITAR", category: "XV", countries: ["germany", "russia"], until: at(4, 18) }] });
    expect(cleared(w, DE, itar, at(3, 10)).ok).toBe(true);
    expect(cleared(w, { ...RF, countries: ["russia"] }, itar, at(3, 10))).toMatchObject({ ok: false, never: true });
  });
  it("does not trade one fault of another visit for a different one", () => {
    // Now the visitor could walk up to the payload; in the vault they could not, but they would see it through g2.
    const w = world({
      rooms: [...world().rooms, { id: "vault", name: "Vault", zone: "controlled", x: 0, y: 0, w: 1, h: 1 }],
      doors: [...world().doors.map((d) => (d.id === "d3" ? { ...d, liveFrom: null } : d)), { id: "d7", a: "hall", b: "vault", liveFrom: 0, before: "open" as const, guards: [], x: 0, y: 0 }],
      glass: [{ id: "g2", a: "office", b: "vault", blind: false, down: [], x: 0, y: 0 }],
      visits: [visit(["dt"], { escort: null })],
    });
    const before = checkVisit(w, w.visits[0]).map((f) => f.kind), move = fixesForItem(w, itar).ways.find((x) => x.kind === "move");
    expect(before).toEqual(["reaches"]);
    expect(move).toBeUndefined();
  });
});
