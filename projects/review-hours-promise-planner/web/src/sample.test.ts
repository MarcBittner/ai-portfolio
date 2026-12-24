import { describe, expect, it } from "vitest";
import { advise, bottleneck } from "./advise";
import { type Plan, moveKey } from "./model";
import { sample } from "./sample";
import { simulate } from "./simulate";

const late = (p: Plan, moves = [] as Parameters<typeof simulate>[1]) => simulate(p, moves).promises.filter((x) => !x.kept).map((x) => x.id);

describe("the guided path", () => {
  it("starts with four of five promises missed and one person who cannot cover them", () => {
    expect(late(sample())).toEqual(["reroute", "photo", "window", "geocoder"]);
    // 130 + 80 x 1.5 Dispatch, 130 + 90 + 45 Tracking, 150 repair; five days of 90 minutes
    expect(bottleneck(sample(), [])).toMatchObject({ person: "ines", need: 665, have: 450, day: 4 });
  });
  it("four moves keep all five", () => {
    const a = advise(sample());
    expect(a.moves.map(moveKey)).toEqual(["order", "back:425", "hand:flaky-1:noor", "pair:Tracking:caleb"]);
    expect(late(sample(), a.moves)).toEqual([]);
    expect(a.exhaustive).toBe(true);
  });
  it("an absence on Wednesday breaks that plan, and the new one gives up the promise that can move", () => {
    const applied = advise(sample()).moves, p = sample();
    p.people[0].away = [2];
    expect(late(p, applied)).toEqual(["reroute"]);
    const a = advise(p);
    expect(a.moves.some((m) => m.kind === "pair")).toBe(false);
    expect(late(p, a.moves)).toEqual(["window"]);
  });
  it("does not take a job away from someone who already agreed to it without a reason", () => {
    const applied = advise(sample()).moves, p = sample();
    p.people[0].away = [2];
    expect(advise(p, new Set(), applied).moves.map(moveKey)).toEqual(["order", "back:425", "back:433", "hand:flaky-1:noor"]);
  });
  it("if that promise must hold too, the price is one day on the other", () => {
    const p = sample();
    p.people[0].away = [2];
    p.promises.find((x) => x.id === "window")!.must = true;
    const first = advise(sample()).moves;
    const second = advise({ ...p, promises: sample().promises }, new Set(), first).moves;
    for (const applied of [first, second]) {
      const a = advise(p, new Set(), applied);
      expect(a.result.promises.filter((x) => !x.kept)).toMatchObject([{ id: "reroute", late: 1 }]);
      expect(a.moves.map(moveKey)).toContain("pair:Tracking:caleb");
    }
  });
});

it("a long queue stays quick and says the search was cut", () => {
  const p = sample();
  for (let i = 0; i < 150; i++) p.changes.push({ ...p.changes[i % 11], id: `z${i}` });
  const a = advise(p);
  expect(a.exhaustive).toBe(false);
  expect(a.tried).toBeLessThan(5000);
});
