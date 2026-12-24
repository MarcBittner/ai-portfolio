import { describe, expect, it } from "vitest";
import { change, person, plan, promised } from "./fixtures";
import { DAYS, type Plan, type Risk } from "./model";
import { effort, simulate } from "./simulate";

const lands = (p: Plan, moves = [] as Parameters<typeof simulate>[1], id = "P") =>
  simulate(p, moves).promises.find((x) => x.id === id)!.lands;

describe("reading time", () => {
  it("comes from lines and the pace for that risk, rounded up to five minutes", () => {
    const bar = { low: 400, medium: 300, high: 200 };
    expect(effort({ lines: 300, risk: "medium" }, bar)).toBe(60);
    expect(effort({ lines: 100, risk: "high" }, bar)).toBe(30);
    expect(effort({ lines: 310, risk: "medium" }, bar)).toBe(65); // 62 minutes
    expect(effort({ lines: 3, risk: "low" }, bar)).toBe(10); // nothing is read in less
  });
});

describe("the queue", () => {
  const two = plan({
    people: [person("owner", 60, ["core"]), person("writer", 60)],
    promises: [promised("P", 0)],
    changes: [change("old", { waited: 5 }), change("due", { waited: 1, promise: "P" })],
  });
  it("oldest first makes promised work wait a day; promise order keeps it", () => {
    expect(lands(two)).toBe(1);
    expect(simulate(two).promises[0]).toMatchObject({ kept: false, late: 1 });
    expect(lands(two, [{ kind: "order" }])).toBe(0);
  });
  it("skips days away", () => {
    const p = { ...two, people: [person("owner", 60, ["core"], [0, 1]), person("writer", 60)] };
    expect(lands(p, [{ kind: "order" }])).toBe(2);
  });
  it("stopping work nobody promised frees the same hour", () => {
    expect(lands(two, [{ kind: "stop", change: "old" }])).toBe(0);
  });
});

describe("missing evidence", () => {
  const p = plan({
    people: [person("owner", 60, ["core"]), person("writer", 60)],
    promises: [promised("P", 1)],
    changes: [change("a", { promise: "P", missing: ["tests"] })],
  });
  const spent = (r: ReturnType<typeof simulate>) =>
    r.blocks.filter((b) => b.person === "owner").reduce((s, b) => s + b.minutes, 0);
  it("costs a second round: read Mon, fixed Tue, half a review Wed", () => {
    const r = simulate(p);
    expect(r.promises[0].lands).toBe(2);
    expect(spent(r)).toBe(90);
  });
  it("sent back first: fixed Mon, one full review Tue", () => {
    const r = simulate(p, [{ kind: "back", change: "a" }]);
    expect(r.promises[0].lands).toBe(1);
    expect(spent(r)).toBe(60);
  });
});

describe("a flaky test is a failing test", () => {
  const p = plan({
    people: [person("owner", 60, ["core"]), person("writer", 60), person("free", 120)],
    promises: [promised("P", 0)],
    changes: [change("a", { promise: "P" })],
    repairs: [{ id: "f", test: "f", area: "core", holder: "owner", minutes: 120 }],
  });
  it("holds the area and eats the holder's review time", () => {
    expect(lands(p)).toBe(2);
  });
  it("clears the same day when someone with time takes it", () => {
    expect(lands(p, [{ kind: "hand", repair: "f", to: "free" }])).toBe(0);
  });
  it("holds a reviewed change until the repair is in", () => {
    const slow = { ...p, people: [person("owner", 60, ["core"]), person("writer", 60), person("free", 40)] };
    const r = simulate(slow, [{ kind: "hand", repair: "f", to: "free" }]);
    expect(r.changes.get("a")).toMatchObject({ reviewed: 0, lands: 2 });
  });
});

describe("a second approver", () => {
  const base = (risk: Risk) => plan({
    people: [person("owner", 120, ["core"]), person("learner", 120), person("writer", 60)],
    promises: [promised("P", 2)],
    changes: ["a", "b", "c", "d"].map((id) => change(id, { lines: risk === "high" ? 400 : 600, risk, promise: "P" })),
  });
  const pair = { kind: "pair", area: "core", learner: "learner", owner: "owner" } as const;
  it("costs Monday for both, then doubles the speed", () => {
    expect(lands(base("medium"))).toBe(3); // four 2 h reviews, one a day
    expect(lands(base("medium"), [pair])).toBe(2); // pairing Mon, two a day Tue and Wed
  });
  it("never approves high risk, so there pairing only costs time", () => {
    const r = simulate(base("high"), [pair]);
    expect(r.promises[0].lands).toBe(4);
    expect(r.blocks.filter((b) => b.person === "learner" && b.kind === "review")).toEqual([]);
  });
});

describe("dead ends", () => {
  it("a sole owner cannot approve their own change", () => {
    const p = plan({
      people: [person("owner", 120, ["core"]), person("other", 120)],
      promises: [promised("P", 4)], changes: [change("a", { author: "owner", promise: "P" })],
    });
    expect(simulate(p).changes.get("a")).toMatchObject({ blocked: true, lands: null });
    expect(simulate(p).promises[0]).toMatchObject({ kept: false, stuck: true });
  });
  it("a promise with no open changes left is already kept", () => {
    expect(simulate(plan({ promises: [promised("P", 0)] })).promises[0].kept).toBe(true);
  });
});

it("never overbooks, never lets authors or non-owners approve, on 400 random plans", () => {
  let seed = 7;
  const rnd = (n: number) => (seed = (seed * 48271) % 2147483647) % n;
  const areas = ["core", "web"];
  for (let i = 0; i < 400; i++) {
    const people = ["a", "b", "c", "d"].map((n) =>
      person(n, rnd(5) * 30, areas.filter(() => rnd(2) === 0), rnd(3) === 0 ? [rnd(DAYS)] : []));
    const p = plan({
      areas, people, promises: [promised("P", rnd(DAYS)), promised("Q", rnd(DAYS), { must: false })],
      changes: Array.from({ length: 8 }, (_, k) => change(`c${k}`, {
        author: people[rnd(4)].id, area: areas[rnd(2)], risk: (["low", "medium", "high"] as const)[rnd(3)],
        lines: 20 + rnd(700), promise: [null, "P", "Q"][rnd(3)], ready: rnd(3), waited: rnd(6), missing: rnd(3) ? [] : ["tests"],
      })),
      repairs: rnd(2) ? [{ id: "f", test: "f", area: "core", holder: people[rnd(4)].id, minutes: 90 }] : [],
    });
    const r = simulate(p, rnd(2) ? [{ kind: "order" }] : []);
    for (const who of people) for (let d = 0; d < DAYS; d++) {
      const used = r.blocks.filter((b) => b.person === who.id && b.day === d).reduce((s, b) => s + b.minutes, 0);
      expect(used).toBeLessThanOrEqual(who.away.includes(d) ? 0 : who.minutes);
    }
    for (const b of r.blocks.filter((x) => x.kind === "review" || x.kind === "second")) {
      const c = p.changes.find((x) => x.id === b.ref)!;
      expect(b.person).not.toBe(c.author);
      expect(people.find((x) => x.id === b.person)!.owns).toContain(c.area);
      expect(b.day).toBeGreaterThanOrEqual(c.ready);
    }
  }
});
