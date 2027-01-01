import { describe, expect, it } from "vitest";
import { LARGE, SMALL_NEW, SMALL_NOW, cents, checkReading, deriveClaims, differences, mergeTable, parseReading } from "../src/rules.js";
import { library } from "../src/library.js";

const lib = library();
const page = (id: string) => lib.packet.find((p) => p.id === id)!;
const facts = (readerOf: (kind: string) => string) =>
  lib.packet.map((p) => ({ page: p.id, kind: p.kind, insurer: p.insurer, text: p.text, reading: parseReading(lib.recorded[readerOf(p.kind)].packet[p.id].answer) }));
const table = (readerOf: (kind: string) => string, reviews: Record<string, number> = {}) => mergeTable(facts(readerOf), reviews);
const row = (t: ReturnType<typeof table>, year: number, insurer: string) => t.rows.find((r) => r.year === year && r.insurer.startsWith(insurer))!;

describe("the insurance traps", () => {
  const t = table(() => LARGE);

  it("derives the reserve when only incurred is printed, and does not add it twice when both are", () => {
    const quarry = deriveClaims(parseReading(lib.recorded[LARGE].packet.p02.answer));
    expect(quarry.find((c) => c.claim === "QH-4401")).toMatchObject({ paid: 6300, held: 11200 });
    const larkspur = deriveClaims(parseReading(lib.recorded[LARGE].packet.p01.answer));
    expect(larkspur.find((c) => c.claim === "LK-22-0311")).toMatchObject({ paid: 21000, held: 14500 });
  });

  it("counts a claim in two lists once, from the list with the later valuation", () => {
    const r = row(t, 2022, "Larkspur");
    expect(r.claims.map((c) => c.claim).sort()).toEqual(["LK-22-0107", "LK-22-0311", "LK-22-0452", "LK-22-0616"]);
    const oven = r.claims.find((c) => c.claim === "LK-22-0311")!;
    expect(oven).toMatchObject({ paid: 33900, held: 0 });
    expect(oven.older.map((o) => o.page)).toEqual(["p01"]);
  });

  it("keeps a reopened claim open with its reserve", () => {
    expect(row(t, 2022, "Larkspur").claims.find((c) => c.claim === "LK-22-0452")).toMatchObject({ status: "reopened", held: 2500 });
  });

  it("takes a recovery off the paid sum", () => {
    expect(row(t, 2025, "Pinwheel").claims.find((c) => c.claim === "PW-5001")!.paid).toBe(5100);
  });

  it("shows a year with a no-claims statement as zero claims with its line, not as a missing page", () => {
    const r = row(t, 2024, "Tidewell");
    expect(r.claims).toEqual([]);
    expect(r.statement).toMatchObject({ page: "p06" });
    expect(page("p06").text.split("\n")[r.statement!.line - 1]).toMatch(/no record of any loss/);
  });

  it("leaves an unreadable figure to a person and builds the rest", () => {
    expect(t.waiting).toEqual([expect.objectContaining({ claim: "TW-1561", page: "p11" })]);
    const after = table(() => LARGE, { "TW-1561": 4200 });
    expect(after.waiting).toEqual([]);
    expect(after.total.held - t.total.held).toBe(4200);
  });

  it("matches the values written before the pages when the large model reads everything", () => {
    expect(differences(t, lib.rightTable({}))).toEqual([]);
    expect(row(t, 2022, "Larkspur").lines.length).toBeGreaterThan(0);
  });
});

describe("the code check on what a model says", () => {
  const large = (id: string) => parseReading(lib.recorded[LARGE].packet[id].answer);

  it("passes a true reading and refuses a figure that is not on the claim's lines", () => {
    const reading = large("p01");
    expect(checkReading(page("p01").text, reading)).toEqual([]);
    reading.claims[0].paid = 8540;
    expect(checkReading(page("p01").text, reading).join()).toContain("8,540");
  });

  it("refuses a reading that drops a claim printed on the page", () => {
    const reading = large("p01");
    reading.claims.pop();
    expect(checkReading(page("p01").text, reading).join()).toContain("LK-22-0616");
  });

  it("refuses a number where the page is unreadable", () => {
    const reading = large("p11");
    reading.claims[1].reserve = 4000;
    reading.claims[1].unreadable = [];
    expect(checkReading(page("p11").text, reading)).not.toEqual([]);
  });

  it("does not catch a swap of two figures that are both on the line, which is why readers are scored", () => {
    expect(checkReading(page("p03").text, parseReading(lib.recorded[SMALL_NEW].packet.p03.answer))).toEqual([]);
  });
});

describe("the count, the release check and the route", () => {
  const right = (r: string) => Object.values(lib.scores[r].kinds).reduce((n, k) => n + k.right, 0);

  it("counts every reader on 100 pages", () => {
    for (const reader of [SMALL_NOW, SMALL_NEW, LARGE]) {
      const s = lib.scores[reader];
      expect(Object.values(s.kinds).reduce((n, k) => n + k.total, 0)).toBe(100);
      expect(s.rightValues + s.wrongValues).toBeGreaterThan(1000);
    }
  });

  it("stops the new small version for the one kind it got worse on, shows the page, and lets it have the other three", () => {
    expect(right(SMALL_NEW)).toBeGreaterThan(right(SMALL_NOW));
    expect(lib.release.filter((r) => !r.allowed).map((r) => r.kind)).toEqual(["pinwheel"]);
    const stop = lib.release.find((r) => r.kind === "pinwheel")!;
    expect(stop.evidence!.what).toMatch(/held in reserve.*read as paid/);
    expect(stop.evidence!.line).toMatch(/^PW-/);
  });

  it("moves pages between the models with the score", () => {
    const small = (t: number) => Object.values(lib.route(t)).filter((r) => r !== LARGE).length;
    expect(small(90)).toBe(4);
    expect(small(92)).toBe(1);
    expect(small(100)).toBe(0);
    expect(lib.route(90).pinwheel).toBe(SMALL_NOW);
  });

  it("shows the price of a low score as a wrong figure in the table", () => {
    expect(differences(table((k) => lib.route(90)[k]), lib.rightTable({})).length).toBeGreaterThan(0);
    expect(differences(table((k) => lib.route(92)[k]), lib.rightTable({}))).toEqual([]);
  });

  it("prices a call from the list price", () => {
    expect(cents(LARGE, 1_000_000, 1_000_000)).toBeCloseTo(2400);
    expect(cents(SMALL_NOW, 1_000_000, 1_000_000)).toBeCloseTo(60);
  });
});
