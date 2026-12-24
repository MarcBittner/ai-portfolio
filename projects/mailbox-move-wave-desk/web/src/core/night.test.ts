import { describe, expect, it } from "vitest";
import { a, config, estate } from "./fixture";
import { nightOptions, smallestHold } from "./night";
import { HOLD_COST, weights, type Config, type Waves } from "./rules";

const wave1 = (names: string[], rest: Waves = {}): Waves => ({ ...Object.fromEntries(names.map((n) => [a(n), 1])), ...rest });

describe("a mailbox fails on the move night", () => {
  // shop fails. ana lives in it (5 days lost a week against 1 for holding ana). bo looks once a quarter.
  const e = estate("ana bo cy shop:Shared", "ana>shop:FullAccess:64 bo>shop:FullAccess:2 cy>bo:Calendar:64");
  const c = config({ pilot: 3 });
  const w = wave1(["ana", "bo", "cy", "shop"]);
  it("holds the person who needs it and lets the others go", () => {
    expect(smallestHold(e, c, w, [a("shop")]).sort()).toEqual([a("ana"), a("shop")]);
  });
  it("follows a keep-together promise", () => {
    expect(smallestHold(e, { ...c, together: [[a("cy"), a("shop")]] }, w, [a("shop")]).sort()).toEqual([a("ana"), a("bo"), a("cy"), a("shop")]);
  });
  it("compares three ways out and replans the later weekends", () => {
    const { options, best } = nightOptions(e, c, w, [a("shop")]);
    expect(best).toBe("group");
    const [only, group, all] = options;
    expect(only.newlyLost.map((l) => l.person).sort()).toEqual([a("ana"), a("bo")]);
    expect(only.total).toBeCloseTo(5 + (5 * 2) / 64);
    expect(group.total).toBeCloseTo(1 + (5 * 2) / 64);
    expect(group.waves![a("shop")]).toBe(2);
    expect(group.cfg.done[a("cy")]).toBe(1);
    expect(group.cfg.next).toBe(2);
    expect(all.heldPeople).toBe(3);
  });
  it("books another weekend when the last one fails", () => {
    const { options } = nightOptions(e, config({ pilot: 3, weekends: 1 }), w, [a("shop")]);
    expect(options[1].cfg.weekends).toBe(2);
    expect(options[1].waves![a("ana")]).toBe(2);
  });
  it("closes a clean night with nothing held", () => {
    const { options, best } = nightOptions(e, config({ pilot: 3, weekends: 1 }), w, []);
    expect(best).toBe("only");
    expect(options[0].held).toEqual([]);
    expect(options[0].cfg.weekends).toBe(1);
  });
  it("looks past a closed weekend for the held group", () => {
    const f = estate("ana:User:Finance bo", "");
    const { options } = nightOptions(f, config({ blackouts: [{ department: "Finance", weekend: 2 }] }), wave1(["ana", "bo"]), [a("ana")]);
    expect(options[0].waves![a("ana")]).toBe(3);
  });
});

it("the hold is the true minimum on 40 small nights (every subset tried)", () => {
  let s = 11;
  const rnd = (n: number) => (s = (s * 48271) % 2147483647) % n;
  const names = ["p0", "p1", "p2", "p3", "p4", "p5", "x", "y", "gone", "later"];
  for (let round = 0; round < 40; round++) {
    const links: string[] = [];
    for (const p of names.slice(0, 6)) for (const t of ["x", "y", "gone", "later"]) if (rnd(10) < 5) links.push(`${p}>${t}:FullAccess:${rnd(64) + 1}`);
    const e = estate(names.map((n) => (n[0] === "p" ? n : `${n}:Shared`)).join(" "), links.join(" "));
    const c: Config = config({ next: 2, weekends: 3, done: { [a("gone")]: 1 } });
    const w: Waves = Object.fromEntries(names.map((n) => [a(n), n === "gone" ? 1 : n === "later" ? 3 : 2]));
    const failed = [a("x"), a("p0")];
    const price = (held: Set<string>) => {
      const moved = (m: string) => m === a("gone") || (w[m] === 2 && !held.has(m));
      let sum = 0;
      for (const l of e.links) if (moved(l.person) !== moved(l.mailbox)) sum += weights(l, "separate").perWeek;
      return sum + [...held].filter((h) => h[0] === "p").length * HOLD_COST;
    };
    let best = Infinity;
    const tonight = names.slice(0, 8).map(a);
    for (let k = 0; k < 256; k++) {
      const held = new Set(tonight.filter((_, i) => k & (1 << i)));
      if (failed.every((f) => held.has(f))) best = Math.min(best, price(held));
    }
    expect(price(new Set(smallestHold(e, c, w, failed)))).toBeCloseTo(best, 6);
  }
});
