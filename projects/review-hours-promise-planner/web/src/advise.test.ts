import { describe, expect, it } from "vitest";
import { advise, bottleneck, candidates, compare, scoreOf, whyLate } from "./advise";
import { change, person, plan, promised } from "./fixtures";
import { moveKey } from "./model";
import { simulate } from "./simulate";

const queue = plan({
  people: [person("owner", 60, ["core"]), person("writer", 60)],
  promises: [promised("P", 0)],
  changes: [change("old", { waited: 5 }), change("due", { waited: 1, promise: "P" })],
});

describe("the smallest fix", () => {
  it("is nothing when every promise already holds", () => {
    const a = advise({ ...queue, promises: [promised("P", 1)] });
    expect(a.moves).toEqual([]);
    expect(a.result.promises.every((p) => p.kept)).toBe(true);
  });
  it("prefers changing the order to stopping work, and says what each move buys", () => {
    const a = advise(queue);
    expect(a.moves.map(moveKey)).toEqual(["order"]);
    expect(a.without[0]).toEqual([{ promise: "P", before: 1, after: 0 }]);
  });
  it("finds another way when the manager rules a move out", () => {
    expect(advise(queue, new Set(["order"])).moves.map(moveKey)).toEqual(["stop:old"]);
  });
  it("puts a promise that can move on hold to save one that must hold", () => {
    const p = plan({
      people: [person("owner", 60, ["core"]), person("writer", 0)],
      promises: [promised("must", 1), promised("can", 0, { must: false })],
      changes: [change("m", { lines: 600, promise: "must" }), change("c", { promise: "can", waited: 3 })],
    });
    const a = advise(p);
    expect(a.moves.map(moveKey)).toEqual(["hold:can"]);
    expect(a.result.promises[0].kept).toBe(true);
  });
  it("does not pretend: with the only approver away it returns the miss", () => {
    const p = plan({
      people: [person("owner", 60, ["core"], [0, 1, 2, 3, 4]), person("writer", 60)],
      promises: [promised("P", 2)], changes: [change("a", { promise: "P", risk: "high" })],
    });
    const a = advise(p);
    expect(a.moves).toEqual([]);
    expect(a.result.promises[0]).toMatchObject({ kept: false, lands: 6 }); // 90 min: 60 next Mon, 30 next Tue
  });
  it("carries no move that could be dropped, and never does worse than doing nothing, on random plans", () => {
    let seed = 11;
    const rnd = (n: number) => (seed = (seed * 48271) % 2147483647) % n;
    for (let i = 0; i < 40; i++) {
      const p = plan({
        areas: ["core", "web"],
        people: ["a", "b", "c"].map((n, k) => person(n, 30 + rnd(4) * 30, k === 0 ? ["core"] : k === 1 ? ["web"] : [])),
        promises: [promised("P", 1 + rnd(4)), promised("Q", 1 + rnd(5), { must: false })],
        changes: Array.from({ length: 6 }, (_, k) => change(`c${k}`, {
          author: ["a", "b", "c"][rnd(3)], area: ["core", "web"][rnd(2)], risk: (["low", "medium", "high"] as const)[rnd(3)],
          lines: 50 + rnd(400), promise: [null, "P", "Q"][rnd(3)], waited: rnd(6), missing: rnd(3) ? [] : ["tests"],
        })),
      });
      const a = advise(p);
      expect(compare(scoreOf(p, []), scoreOf(p, a.moves))).toBeGreaterThanOrEqual(0);
      a.moves.forEach((_, k) => {
        const less = a.moves.filter((__, j) => j !== k);
        expect(compare(scoreOf(p, less), scoreOf(p, a.moves))).toBeGreaterThan(0);
      });
    }
  });
});

describe("candidates", () => {
  it("offers no pairing where only high-risk work waits, and no hold on a promise that must hold", () => {
    const p = plan({
      people: [person("owner", 60, ["core"]), person("writer", 60), person("x", 60)],
      promises: [promised("P", 1)], changes: [change("a", { promise: "P", risk: "high" })],
    });
    expect(candidates(p).map(moveKey)).toEqual(["order"]);
  });
});

describe("explanations", () => {
  it("names the person whose own hours cannot cover what only they may do", () => {
    const p = plan({
      people: [person("owner", 60, ["core"]), person("writer", 60)],
      promises: [promised("P", 2)],
      changes: [change("a", { promise: "P", lines: 600 }), change("b", { promise: "P", lines: 600 })],
    });
    expect(bottleneck(p, [])).toMatchObject({ person: "owner", need: 240, have: 180, day: 2, areas: ["core"] });
  });
  it("shows what the hours are made of: reading, second looks, a repair and pairing", () => {
    const p = plan({
      people: [person("owner", 60, ["core"]), person("writer", 60), person("x", 60)],
      promises: [promised("P", 2)],
      changes: [change("a", { promise: "P", lines: 600, risk: "medium", missing: ["tests"] }), change("b", { promise: "P", risk: "high", lines: 200 })],
      repairs: [{ id: "f", test: "f", area: "core", holder: "owner", minutes: 30 }],
    });
    expect(bottleneck(p, [])).toMatchObject({ reading: 240, repairs: 30, pairing: 0, need: 270 }); // 120 + 60 again + 60
  });
  it("does not blame a person when a second approver exists", () => {
    const p = { ...queue, people: [...queue.people, person("two", 60, ["core"])] };
    expect(bottleneck(p, [])).toBeNull();
  });
  it("gives the cause that applies: queue, second round, failing test, no approver", () => {
    expect(whyLate(queue, [], simulate(queue), "P")).toContain("first reads #old, which nobody promised");
    const round = plan({
      people: [person("owner", 60, ["core"]), person("writer", 60)], promises: [promised("P", 1)],
      changes: [change("a", { promise: "P", missing: ["tests"] })],
    });
    expect(whyLate(round, [], simulate(round), "P")).toContain("comes back once for tests");
    const flaky = { ...round, changes: [change("a", { promise: "P" })], promises: [promised("P", 0)],
      repairs: [{ id: "f", test: "slow test", area: "core", holder: "writer", minutes: 120 }] };
    expect(whyLate(flaky, [], simulate(flaky), "P")).toContain("slow test");
    const sole = { ...round, changes: [change("a", { promise: "P", author: "owner" })] };
    expect(whyLate(sole, [], simulate(sole), "P")).toContain("may approve");
  });
});
