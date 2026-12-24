import { describe, expect, it } from "vitest";
import { evaluate } from "../src/core/evaluate";
import { topOf } from "../src/core/views";
import { gateWidth, laneClear, occupantLoad, wheelchairByCode } from "../src/core/rules";
import type { CheckId, Item, Project } from "../src/core/types";
import { add, brief, field, gates, item, project, req } from "./helpers";

const check = (p: Project, id: CheckId, take: string[] = p.requests.map((r) => r.id)) => evaluate(p, take).checks.find((c) => c.id === id)!;

describe("fire lane", () => {
  const lane = item("L", "lane", 0, 100, 400, 26);
  const north = item("A", "vehicle", 50, 80, 30, 24); // reaches y 104: takes 4 ft, leaves 22
  const south = item("B", "generator", 60, 122, 30, 12); // starts at y 122: takes 4 ft, leaves 22

  it("measures the clear width left by one obstruction", () => {
    expect(laneClear(lane, [north]).width).toBe(22);
    expect(laneClear(lane, [south]).width).toBe(22);
  });
  it("adds up two obstructions that each pass alone: 26 - 4 - 4 = 18", () => {
    expect(laneClear(lane, [north, south]).width).toBe(18);
  });
  it("treats two pinches closer than one truck length as one", () => {
    expect(laneClear(lane, [north, { ...south, x: 110 }]).width).toBe(18);
    expect(laneClear(lane, [north, { ...south, x: 130 }]).width).toBe(22);
  });
  it("measures a lane that runs north to south the same way", () => {
    expect(laneClear(item("L", "lane", 100, 0, 26, 400), [item("A", "tent", 90, 50, 14, 30)]).width).toBe(22);
  });
  it("fails the pair and passes each one", () => {
    const p = project([lane], [req("A", [add(north)]), req("B", [add(south)])]);
    expect(check(p, "lane", ["A"]).ok).toBe(true);
    expect(check(p, "lane", ["B"]).ok).toBe(true);
    expect(check(p, "lane").ok).toBe(false);
    expect(check(p, "lane").value).toContain("18");
  });
  it("takes the widest side when something stands in the middle", () => {
    expect(laneClear(lane, [item("M", "structure", 10, 110, 5, 4)]).width).toBe(12);
  });
});

describe("tent separation", () => {
  const t1 = item("T1", "tent", 30, 60, 100, 100, 15, "storage"); // 10,000 sq ft
  const t2 = (d: number, use: Item["use"] = "storage") => item("T2", "tent", 30, 170, 60, d, 15, use); // 10 ft south of T1

  it("lets close tents count as one group up to 15,000 sq ft", () => {
    expect(check(project([t1, t2(83)]), "tents").ok).toBe(true); // 14,980
    expect(check(project([t1, t2(84)]), "tents").ok).toBe(false); // 15,040
  });
  it("gives a kitchen tent no such exception", () => {
    expect(check(project([t1, t2(20, "kitchen")]), "tents").ok).toBe(false);
  });
  it("counts a chain of tents as one group", () => {
    const chain = [item("A", "tent", 30, 30, 60, 90, 15, "storage"), item("B", "tent", 30, 130, 60, 90, 15, "storage"), item("C", "tent", 30, 230, 60, 90, 15, "storage")];
    expect(check(project(chain), "tents").ok).toBe(false); // 16,200, though no pair is above 10,800
  });
  it("needs 20 ft to vehicles, engines, buildings, stands and the lot line, at any size", () => {
    const small = item("T", "tent", 50, 50, 10, 10, 15, "storage");
    for (const kind of ["vehicle", "generator", "building", "structure"] as const) {
      expect(check(project([small, item("X", kind, 79, 50, 10, 10)]), "tents").ok).toBe(false);
      expect(check(project([small, item("X", kind, 80, 50, 10, 10)]), "tents").ok).toBe(true);
    }
    expect(check(project([{ ...small, x: 19 }]), "tents").ok).toBe(false);
    expect(check(project([{ ...small, x: 20 }]), "tents").ok).toBe(true);
  });
  it("measures corner to corner: 12 and 16 ft apart is 20 ft", () => {
    const small = item("T", "tent", 50, 50, 10, 10, 15, "storage");
    expect(check(project([small, item("X", "generator", 72, 76, 10, 10)]), "tents").ok).toBe(true);
    expect(check(project([small, item("X", "generator", 71, 76, 10, 10)]), "tents").ok).toBe(false);
  });
});

describe("exits", () => {
  const hall = (area: number) => item("H", "tent", 30, 60, area / 100, 100, 15, "standing"); // 5 sq ft a person

  it("turns floor area into people by use", () => {
    expect(occupantLoad([item("H", "tent", 0, 0, 100, 90, 0, "hospitality")], 0)).toBe(600);
    expect(occupantLoad([item("K", "tent", 0, 0, 30, 21, 0, "kitchen")], 0)).toBe(4); // 630 / 200, rounded up
    expect(occupantLoad([item("P", "wheelchair", 0, 0, 50, 8)], 100)).toBe(120); // 10 spaces and 10 companions
  });
  it("passes 5,760 people through four 24 ft gates and no more", () => {
    const p = (extra: Item[]) => project([hall(11_000), ...extra], [], { gateInchPerPerson: 0.5 }); // 2,200 people, 96 ft = 2,304 people
    expect(check(p([]), "exits").ok).toBe(true);
    expect(check(p([item("O", "tent", 180, 300, 70, 35, 15, "hospitality")]), "exits").ok).toBe(false); // 164 more: 2,364
  });
  it("must still pass half the people with the largest gate lost", () => {
    const small = gates.map((g, i) => ({ ...g, w: i === 0 ? 90 : 6 })); // 90 + 18 ft: 6,480 people, or 1,080 without G1
    const p = { ...project([hall(11_000)]), plan: [item("F", "field", 150, 175, 100, 50), ...small, hall(11_000)] };
    const c = check(p, "exits");
    expect(c.ok).toBe(false); // 2,200 people need 1,100
    expect(c.notes.join(" ")).toContain("G1");
  });
  it("asks for four gates above 1,000 people", () => {
    const p = { ...project([]), plan: [item("F", "field", 150, 175, 100, 50), ...gates.slice(0, 3), hall(6000)] };
    expect(check(p, "exits").ok).toBe(false);
    expect(check({ ...p, plan: [...p.plan.slice(0, 4), hall(5000)] }, "exits").ok).toBe(true); // exactly 1,000: three
  });
  it("counts only the part of a gate that nothing stands in front of", () => {
    const g = item("G", "gate", 100, 397, 40, 3);
    const at = (y: number, x = 90) => item("T", "tent", x, y, 20, 10);
    expect(gateWidth(g, [at(380)], brief)).toBe(30); // covers x 100 to 110
    expect(gateWidth(g, [at(361)], brief)).toBe(40); // ends 26 ft from the fence line at 397
    expect(gateWidth(g, [at(380, 102)], brief)).toBe(18); // leaves 2 ft (too narrow to count) and 18 ft
  });
  it("works for a gate on the west fence", () => {
    expect(gateWidth(item("G", "gate", 0, 100, 3, 40), [item("T", "tent", 10, 90, 10, 20)], brief)).toBe(30);
  });
});

describe("wheelchair spaces", () => {
  it("follows the state table", () => {
    const cases = [[3, 0], [25, 1], [50, 2], [150, 4], [300, 5], [500, 6], [501, 7], [600, 7], [601, 8], [5000, 51]];
    for (const [seats, need] of cases) expect(wheelchairByCode(seats), `${seats} seats`).toBe(need);
  });
  it("never asks for fewer above 5,000 seats than at 5,000", () => {
    expect(wheelchairByCode(5001)).toBe(51); // the printed row gives 47
    expect(wheelchairByCode(6200)).toBe(52); // 46 + 6
  });
});

describe("seats with a full view", () => {
  // 38 x 11 ft: 20 seats in each of 4 rows, 80 seats, facing south to the field at y 175.
  const stand = item("S", "stand", 181, 130, 38, 11);
  const cam = (h: number, y = 155) => item("C", "camera", 196, y, 8, 6, h);

  it("counts every seat of a clear stand", () => {
    expect(evaluate(project([stand], []), []).analysis.views).toMatchObject([{ installed: 80, clear: 80 }]);
  });
  it("loses seats behind a tall platform, and none behind one below every sight line", () => {
    // Front row eye: 5.5 ft up at y 139.6. Its line to the field centre (y 200) is 5.5 x 39 / 60.4 = 3.55 ft up at y 161.
    // The field points 25 ft either side are the same distance south, so 3.5 ft clears all of them.
    expect(evaluate(project([stand, cam(3.5)]), []).analysis.views[0].clear).toBe(80);
    expect(evaluate(project([stand, cam(8)]), []).analysis.views[0].clear).toBeLessThan(40);
  });
  it("measures a platform on a stand from the row it stands on, not from the ground", () => {
    // Rear edge at y 135: 6 ft in from the front edge at y 141, so on the third row, whose floor is 1.5 + 2 x 1.25 = 4 ft up.
    expect(topOf(cam(3, 135), [stand], field)).toBe(7);
    expect(topOf(cam(3), [stand], field)).toBe(3);
    // The last row, 1.4 ft behind, has eyes at 9.25 ft: over a top at 4.5 ft, but not over one at 10 ft.
    const clear = (h: number) => evaluate(project([stand, cam(h, 135)]), []).analysis.views[0];
    expect(clear(0.5).installed - clear(0.5).clear).toBe(0);
    expect(clear(6).installed - clear(6).clear).toBeGreaterThan(3);
  });
  it("removes the seats a platform stands on", () => {
    // 8 x 6 ft over the stand from x 196, y 130: seat centres at 196.95, 198.85, 200.75, 202.65; rows centred 4.125 and 1.375 ft in.
    const v = evaluate(project([stand, cam(0.5, 130)]), []).analysis.views[0];
    expect(v.installed).toBe(72);
  });
  it("counts blocked wheelchair spaces too", () => {
    const deck = item("W", "wheelchair", 180, 145, 40, 8, 1);
    expect(check(project([deck]), "wheelchair").value).toContain("8");
    const blocked = check(project([deck, cam(12)], [], { paraSeatsOnSale: 800 }), "wheelchair"); // 1% of 800 is 8
    expect(blocked.ok).toBe(false);
  });
});

describe("fit and money", () => {
  it("finds overlaps, and allows platforms on a stand", () => {
    const stand = item("S", "stand", 181, 130, 38, 11);
    expect(check(project([stand, item("W", "wheelchair", 181, 130, 20, 8)]), "fits").ok).toBe(true);
    expect(check(project([stand, item("T", "structure", 181, 130, 20, 8)]), "fits").ok).toBe(false);
    expect(check(project([item("T", "structure", 395, 100, 20, 8)]), "fits").ok).toBe(false);
  });
  it("refuses two requests that change the same item", () => {
    const p = project([item("T", "structure", 30, 60, 20, 10)], [
      req("A", [{ action: "change", id: "T", to: { w: 30 } }]), req("B", [{ action: "change", id: "T", to: { x: 40 } }])]);
    expect(check(p, "fits", ["A"]).ok).toBe(true);
    expect(check(p, "fits").ok).toBe(false);
  });
  it("prices growth at the rate, shrinkage at the credit and a move at the fee", () => {
    const t = item("T", "tent", 30, 60, 50, 40, 15, "storage"); // 2,000 sq ft at $10
    const cost = (to: object) => evaluate(project([t], [req("A", [{ action: "change", id: "T", to }])]), ["A"]).cost;
    expect(cost({ w: 60 })).toBe(4000);
    expect(cost({ w: 40 })).toBe(-2000);
    expect(cost({ x: 35 })).toBe(1000);
    expect(evaluate(project([t], [req("A", [{ action: "remove", id: "T" }])]), ["A"]).cost).toBe(-10_000);
    expect(evaluate(project([], [req("A", [add(t)])]), ["A"]).cost).toBe(20_000);
  });
});
