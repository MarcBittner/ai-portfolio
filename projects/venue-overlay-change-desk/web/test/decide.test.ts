import { describe, expect, it } from "vitest";
import { counterOffer } from "../src/core/counter";
import { addWorkingDays, workingDaysBetween } from "../src/core/dates";
import { evaluate, withRequest } from "../src/core/evaluate";
import { search } from "../src/core/search";
import type { Reviewer } from "../src/core/types";
import { add, item, project, req } from "./helpers";

const lane = item("L", "lane", 0, 100, 400, 26);
const north = add(item("A", "vehicle", 50, 80, 30, 24));
const south = add(item("B", "generator", 60, 122, 30, 12));

describe("working days", () => {
  it("skips weekends", () => {
    expect(addWorkingDays("2027-03-01", 4)).toBe("2027-03-05"); // Monday to Friday
    expect(addWorkingDays("2027-03-01", 5)).toBe("2027-03-08");
    expect(addWorkingDays("2027-03-06", 1)).toBe("2027-03-08"); // from a Saturday
    expect(workingDaysBetween("2027-03-01", "2027-03-26")).toBe(19);
    expect(workingDaysBetween("2027-03-26", "2027-03-01")).toBe(-19);
  });
});

describe("reviews", () => {
  const reviewers: Reviewer[] = [
    { id: "ticketing", name: "Ticketing", stage: "internal", days: 5, watches: ["views"] },
    { id: "tv", name: "Broadcast", stage: "internal", days: 2, watches: ["broadcast"] },
    { id: "fire", name: "Fire", stage: "outside", days: 10, watches: ["fire"] },
    { id: "plan", name: "Plan check", stage: "outside", days: 12, watches: ["structures"] },
  ];
  const stand = item("S", "stand", 181, 130, 38, 11);
  const requests = [req("TV", [north]), req("SEATS", [{ action: "change", id: "S", to: { w: 57 } }])];
  const p = { ...project([lane, stand], requests), reviewers };

  it("asks only those whose facts changed", () => {
    expect(evaluate(p, ["TV"]).reviews.map((r) => r.id)).toEqual(["tv", "fire"]);
    expect(evaluate(p, []).reviews).toEqual([]);
  });
  it("starts an outside review when the slowest internal answer it rests on is in", () => {
    const r = evaluate(p, ["TV", "SEATS"]).reviews;
    const day = Object.fromEntries(r.map((x) => [x.id, x.doneDay]));
    // Drawings 3. Broadcast 3+2 = 5. Ticketing 3+5 = 8. Fire waits for Broadcast only: 5+10. Plan check waits for Ticketing: 8+12.
    expect(day).toEqual({ tv: 5, ticketing: 8, fire: 15, plan: 20 });
  });
  it("fails when the last answer lands after the freeze, and says who", () => {
    const c = evaluate(p, ["TV", "SEATS"]).checks.find((x) => x.id === "reviews")!;
    expect(c.ok).toBe(false); // day 20, freeze is day 19
    expect(c.notes.join(" ")).toContain("Plan check");
    expect(evaluate(p, ["TV"]).checks.find((x) => x.id === "reviews")!.ok).toBe(true);
  });
});

describe("the best package", () => {
  it("names the pair that only fails together, and keeps the one that matters more", () => {
    const p = project([lane], [req("A", [north], "Could"), req("B", [south], "Should")]);
    const s = search(p);
    expect(s.conflicts).toEqual([{ check: "lane", ids: ["A", "B"] }]);
    expect(s.best.ids).toEqual(["B"]);
    expect(s.out.A.fails).toEqual([{ check: "lane", withIds: ["B"] }]);
  });
  it("puts one Must above any number of Shoulds", () => {
    const wide = add(item("W", "structure", 20, 98, 300, 12)); // blocks 10 ft of the lane, so nothing else changes the verdict
    const p = project([lane], [req("M", [north], "Must"), req("S1", [south]), req("S2", [add(item("C", "generator", 60, 140, 5, 5))]), req("W", [wide], "Could")]);
    expect(search(p).best.ids).toEqual(["M", "S2"]);
  });
  it("sees that one request makes room for another", () => {
    // Four 24 ft gates at 0.5 in pass 2,304. The hall brings 2,400. Six feet more gate passes 2,448.
    const hall = add(item("H", "tent", 30, 60, 120, 100, 15, "standing"));
    const p = project([], [req("HALL", [hall], "Must"), req("GATE", [{ action: "change", id: "G1", to: { w: 30 } }], "Could")], { gateInchPerPerson: 0.5, contingency: 1e6 });
    const s = search(p);
    expect(s.best.ids).toEqual(["HALL", "GATE"]);
    expect(s.needs).toEqual([{ id: "HALL", needs: "GATE", check: "exits" }]);
  });
  it("takes the cheaper of two equal packages", () => {
    const p = project([], [req("BIG", [add(item("X", "structure", 30, 60, 40, 20))]), req("SMALL", [add(item("Y", "structure", 30, 60, 20, 20))])]);
    expect(search(p).best.ids).toEqual(["SMALL"]);
  });
  it("prices a yes: what else has to go", () => {
    const p = project([lane], [req("A", [north], "Could"), req("B", [south], "Should")]);
    expect(search(p).out.A.toSayYes).toMatchObject({ ids: ["A"], lost: ["B"], gained: [] });
  });
  it("obeys a pin, even when the pin costs something else", () => {
    const p = project([lane], [req("A", [north], "Could"), req("B", [south], "Should")]);
    expect(search(p, { A: "in" }).best.ids).toEqual(["A"]);
    expect(search(p, { B: "out" }).best.ids).toEqual(["A"]);
  });
  it("says so when nothing passes, and offers the package with the fewest failures", () => {
    const p = project([item("T", "tent", 5, 60, 10, 10, 10, "storage")], [req("FIX", [{ action: "change", id: "T", to: { x: 30 } }], "Could")]);
    expect(search(p, { FIX: "out" }).best.ok).toBe(false);
    expect(search(p).best).toMatchObject({ ok: true, ids: ["FIX"] });
  });
  it("refuses more than ten open requests", () => {
    const many = Array.from({ length: 11 }, (_, i) => req(`R${i}`, []));
    expect(() => search(project([], many))).toThrow(/10/);
  });
});

describe("a counter-offer", () => {
  it("finds the smallest move that passes with the others in place", () => {
    const p = project([lane], [req("A", [north]), req("B", [south])]);
    const c = counterOffer(p, "B", ["A"]);
    expect(c.found).toBe(true);
    if (!c.found) return;
    expect(c.scale).toBe(1);
    expect([c.dx, c.dy]).toEqual([0, 5]); // clear of the lane at y 127
    const fixed = withRequest(p, "B", c.ops);
    expect(evaluate(fixed, ["A", "B"]).ok).toBe(true);
  });
  it("makes it smaller when no place is large enough", () => {
    const box = [item("N", "structure", 30, 200, 100, 10), item("S", "structure", 30, 250, 100, 10), item("W", "structure", 20, 200, 10, 60), item("E", "structure", 130, 200, 10, 60)];
    const p = project(box, [req("A", [add(item("X", "structure", 40, 205, 60, 50))])]); // the room is 100 x 40 ft
    const c = counterOffer(p, "A", [], 40);
    expect(c.found && c.scale).toBe(0.8);
  });
  it("says what stands in the way when there is none", () => {
    const p = project([], [req("A", [add(item("X", "structure", 40, 60, 60, 50))])], { contingency: 10 });
    const c = counterOffer(p, "A", []);
    expect(c.found).toBe(false);
    if (!c.found) expect(c.blockers[0].check).toBe("budget");
  });
});
