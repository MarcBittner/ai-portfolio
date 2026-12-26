import { describe, expect, it } from "vitest";
import { advise, briefs, changes, reordered } from "../src/advice";
import { approve, current, solve } from "../src/engine";
import { SECOND_FAILURE, STORY_KIT, sample } from "../src/sample";
import { faultsOf, fromCsv, toCsv } from "../src/tables";
import type { Program } from "../src/types";

const late = (x: { visits: { venue: string; late: number }[] }) => x.visits.filter((v) => v.late).map((v) => [v.venue, v.late]);

describe("the guided path", () => {
  const p = sample();
  it("starts from a program that was on time before the test failed", () => {
    const h = sample();
    Object.assign(h.kits.find((k) => k.id === STORY_KIT)!, { state: "stock", date: h.today + 7 });
    expect(current(h).loss).toBe(0);
  });
  it("one failed test costs three openings", () => {
    // Dallas 47 days late: 420k + 47 x 9k. Bogotá 48: 190k + 48 x 5k. Santiago 49: 240k + 49 x 6k.
    expect(late(current(p))).toEqual([["Dallas", 47], ["Bogotá", 48], ["Santiago", 49]]);
    expect(current(p).loss).toBe(843_000 + 430_000 + 534_000);
  });
  it("gives up the room that is cheapest to lose and saves the rest", () => {
    const a = advise(p);
    expect(late(a.plan!)).toEqual([["Bogotá", 3]]);
    // 3 moves at 12k, 2 crew changes at 6k, air 88k, nights 24k; 190k + 3 x 5k lost.
    expect(a.plan).toMatchObject({ spend: 160_000, loss: 205_000, proven: true });
    expect(a.airOnly).toMatchObject({ spend: 88_000, loss: 1_347_000 });
  });
  it("shows the worth of an action as the extra cost of the best plan without it", () => {
    const a = advise(p);
    // Zero is possible: another plan of the same cost may exist.
    for (const act of a.plan!.actions) expect(a.worth[act.id]).toBeGreaterThanOrEqual(0);
    expect(a.worth[`air:${STORY_KIT}`]).toBe(solve(p, new Set([`air:${STORY_KIT}`]))!.total - a.plan!.total);
  });
  it("recovers again when the second test fails after approval", () => {
    const q = approve(p, solve(p)!);
    q.kits.find((k) => k.id === STORY_KIT)!.date += SECOND_FAILURE;
    expect(late(current(q))).toEqual([["Bogotá", 13], ["São Paulo", 9]]);
    const s = solve(q)!;
    expect(late(s)).toEqual([["Bogotá", 13]]);
    expect(s.spend).toBe(12_000);
    expect(q.committed).toBe(160_000);
  });
  it("names what changed when a rule changes", () => {
    const q: Program = { ...p, limit: 100_000 };
    const c = changes(p, solve(p), solve(q));
    expect(c.gone).toContain("Fly motion seat set SEAT-01 to Bogotá instead of shipping it by sea");
    expect(advise(q).noLimit?.spend).toBe(160_000);
  });
  it("puts every decision into a message", () => {
    const s = solve(p)!;
    const [hq, partners, team] = briefs(p, s).map((b) => b.text);
    expect(hq).toContain("SEAT-01 passes its acceptance test by 12 Feb and ships by air to Bogotá, on site 22 Feb");
    expect(partners).toContain('Bogotá: opens Mon, 8 Mar 2027, 3 days after "Deepwater Nine"');
    for (const a of s.actions) if (a.type === "move") expect(team).toContain(a.kit);
    expect(reordered(p, s)).toEqual([]);
  });
});

describe("the reader's own tables", () => {
  const p = sample();
  const text = () => ({ rooms: toCsv(p, "rooms"), kits: toCsv(p, "kits"), crews: toCsv(p, "crews") });
  it("come back unchanged after export and import", () => {
    expect(fromCsv(p, text())).toEqual({ program: p, faults: [] });
  });
  it("may be pasted from a spreadsheet, with tabs", () => {
    const t = text();
    t.crews = t.crews.replace(/,/g, "\t");
    expect(fromCsv(p, t).faults).toEqual([]);
  });
  it("names the table, line and column of each fault", () => {
    const t = text();
    t.kits = t.kits.replace("2027-02-12", "12/02/2027");
    t.crews = t.crews.replace("95000", "-5");
    expect(fromCsv(p, t).faults).toEqual([
      'kits line 2, date: "12/02/2027" is not a date like 2027-02-12', 'crews line 5, fee: "-5" is not a whole number of 0 or more',
    ]);
  });
  it("refuses a table that would give a meaningless plan", () => {
    const t = text();
    t.kits = t.kits.split("\n").filter((l) => !l.startsWith("SEAT-02")).join("\n").replace("SEAT-05,seats,380 V 50 Hz", "SEAT-05,seats,208 V 60 Hz");
    expect(fromCsv(p, t).faults).toEqual([
      "Room Toronto needs one motion seat set and has 0", "Room Santiago: SEAT-05 does not fit (power or size)",
    ]);
    expect(fromCsv(p, { ...text(), rooms: "" }).faults).toEqual(["rooms: the table is empty"]);
    expect(faultsOf({ ...p, venues: [...p.venues, p.venues[0]] })).toContain('Room "Dallas" is listed twice');
  });
});

it("stays quick and honest on the hardest tables it accepts", () => {
  // Nine equal rooms, one crew queue and every set late: nothing prunes well.
  const p = sample();
  const base = p.venues[0];
  p.venues = Array.from({ length: 9 }, (_, i) => ({ ...base, id: `R${i}`, name: `R${i}`, crew: ["Crew A", "Crew B", "Crew C"][i % 3], visit: 1 + Math.floor(i / 3) }));
  const set = p.kits.filter((k) => k.venue === "Dallas");
  p.kits = p.venues.flatMap((v, i) => set.map((k) => ({ ...k, id: `${k.kind}-${i}`, venue: v.id, state: "factory" as const, date: p.today + i })));
  expect(faultsOf(p)).toEqual([]);
  const t = performance.now();
  const s = solve(p)!;
  expect(performance.now() - t).toBeLessThan(10_000);
  expect(s.proven).toBe(false);
  expect(s.total).toBeLessThanOrEqual(current(p).total);
});
