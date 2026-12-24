import { describe, expect, it } from "vitest";
import { a, config, estate } from "./fixture";
import { explain, solve } from "./planner";
import { review, type Config, type Waves } from "./rules";

const cost = (e: ReturnType<typeof estate>, c: Config, w: Waves) => review(e, c, w).cost;

describe("the cost of a split, worked out by hand", () => {
  // 32 of 64 working days is half of every day; one weekend apart is five working days.
  const e = estate("ana shop:Shared", "ana>shop:FullAccess+SendAs:32");
  it("two tenants: half of five days, for each weekend apart", () => {
    expect(cost(e, config(), { [a("ana")]: 1, [a("shop")]: 2 })).toBeCloseTo(2.5);
    expect(cost(e, config({ weekends: 3 }), { [a("ana")]: 3, [a("shop")]: 1 })).toBeCloseTo(5);
    expect(cost(e, config(), { [a("ana")]: 1, [a("shop")]: 1 })).toBe(0);
  });
  it("hybrid: nothing stops, but Outlook and Send As each need one manual step", () => {
    const r = review(e, config({ path: "hybrid" }), { [a("ana")]: 1, [a("shop")]: 2 });
    expect(r.cost).toBeCloseTo(0.5);
    expect(r.people).toEqual([]);
  });
  it("hybrid: send on behalf alone costs nothing", () => {
    const only = estate("ana bo", "ana>bo:SendOnBehalf:64");
    expect(cost(only, config({ path: "hybrid" }), { [a("ana")]: 1, [a("bo")]: 2 })).toBe(0);
  });
  it("counts a person as locked out only on the Mondays in between, and only if they used it", () => {
    const f = estate("ana bo shop:Shared", "ana>shop:FullAccess:64 bo>shop:FullAccess:0");
    const r = review(f, config({ weekends: 3 }), { [a("ana")]: 1, [a("bo")]: 1, [a("shop")]: 3 });
    expect(r.weekends.map((w) => w.lockedOut.length)).toEqual([1, 1, 0]);
  });
  it("without an audit file every grant counts as used every day", () => {
    const f = estate("ana shop:Shared", "ana>shop:FullAccess");
    f.links[0].days = null;
    expect(cost(f, config(), { [a("ana")]: 1, [a("shop")]: 2 })).toBe(5);
  });
});

describe("choosing weekends", () => {
  it("keeps two teams whole although the file splits them", () => {
    const e = estate("a1 a2 b1 b2 a:Shared b:Shared", "a1>a:FullAccess:64 a2>a:FullAccess:64 b1>b:FullAccess:64 b2>b:FullAccess:64");
    const s = solve(e, config());
    expect(cost(e, config(), s.waves!)).toBe(0);
  });
  it("cuts the access that is used least", () => {
    const e = estate("a b c shop:Shared", "a>shop:FullAccess:60 b>shop:FullAccess:50 c>shop:FullAccess:3");
    const w = solve(e, config()).waves!;
    expect(w[a("a")]).toBe(w[a("shop")]);
    expect(w[a("b")]).toBe(w[a("shop")]);
    expect(w[a("c")]).not.toBe(w[a("shop")]);
  });
  it("respects a closed weekend even when it splits a pair", () => {
    const e = estate("ana:User:Finance bo cy shop:Shared:Sales", "ana>shop:FullAccess:64 bo>shop:FullAccess:64 cy>shop:FullAccess:64");
    const c = config({ blackouts: [{ department: "Finance", weekend: 1 }, { department: "Sales", weekend: 2 }] });
    const w = solve(e, c).waves!;
    expect([w[a("ana")], w[a("shop")]]).toEqual([2, 1]);
    expect(review(e, c, w).broken).toEqual([]);
  });
  it("finds the true optimum on 40 small estates (every assignment tried)", () => {
    let s = 7;
    const rnd = (n: number) => (s = (s * 48271) % 2147483647) % n;
    for (let round = 0; round < 40; round++) {
      const names = ["p0", "p1", "p2", "p3", "p4", "x:Shared", "y:Shared"];
      const links: string[] = [];
      for (let i = 0; i < 5; i++) for (const t of ["x", "y", `p${(i + 1) % 5}`]) if (rnd(10) < 6) links.push(`p${i}>${t}:FullAccess:${rnd(64) + 1}`);
      const e = estate(names.join(" "), links.join(" "));
      const c = config({ path: round % 4 ? "separate" : "hybrid", weekends: 3, pilot: 1, blackouts: round % 2 ? [{ department: "Any", weekend: 0 }] : [] });
      let best = Infinity;
      for (let k = 0; k < 3 ** 7; k++) {
        const w: Waves = {};
        let v = k;
        for (const m of e.mailboxes) { w[m.address] = (v % 3) + 1; v = Math.floor(v / 3); }
        const r = review(e, c, w);
        if (!r.broken.length) best = Math.min(best, r.cost);
      }
      const got = review(e, c, solve(e, c).waves!);
      expect(got.broken).toEqual([]);
      expect(got.cost).toBeLessThanOrEqual(best + 0.02);
    }
  });
  it("moves a mailbox nobody shares on the first weekend it can", () => {
    const e = estate("a b c d room:Room", "a>b:FullAccess:9");
    for (const next of [1, 2]) expect(solve(e, config({ next, weekends: 4 })).waves![a("room")]).toBe(next);
  });
  it("gives the same plan twice", () => {
    const e = estate("a b c d x:Shared", "a>x:FullAccess:9 b>x:FullAccess:9 c>x:FullAccess:9 d>x:FullAccess:9");
    expect(solve(e, config()).waves).toEqual(solve(e, config()).waves);
  });
});

describe("when no plan fits", () => {
  const e = estate("a b c d e", "");
  it("says how many weekends are needed", () => {
    const s = solve(e, config());
    expect(s.waves).toBeNull();
    expect(s.conflicts[0].fix?.weekends).toBe(3);
  });
  it("offers no number of weekends that the page itself refuses", () => {
    const many = estate(Array.from({ length: 201 }, (_, i) => `p${i}`).join(" "), "");
    const s = solve(many, config({ pilot: 1, later: 1 }));
    expect(s.waves).toBeNull();
    expect(s.conflicts[0].text).toMatch(/at most 200 weekends/);
    expect(s.conflicts[0].fix).toBeUndefined();
  });
  it("refuses a keep-together group larger than any weekend", () => {
    const s = solve(e, config({ weekends: 3, together: [[a("a"), a("b")], [a("b"), a("c")]] }));
    expect(s.conflicts[0].text).toMatch(/^3 people must move together/);
    expect(s.conflicts[0].fix?.dropTogether).toBe(true);
  });
  it("names the department whose weekends are all closed", () => {
    const f = estate("ana:User:Finance bo", "");
    const s = solve(f, config({ blackouts: [1, 2].map((weekend) => ({ department: "Finance", weekend })) }));
    expect(s.conflicts[0].text).toBe("No weekend is left for ana: every open one is closed to them, too small or too early.");
  });
  it("does not loop when later weekends take nobody", () => expect(solve(e, config({ later: 0 })).waves).toBeNull());
});

describe("explaining a split", () => {
  it("blames the closed weekend", () => {
    const e = estate("ana:User:Finance shop:Shared:Sales", "ana>shop:FullAccess:64");
    const c = config({ blackouts: [{ department: "Finance", weekend: 1 }] });
    const w = { [a("ana")]: 2, [a("shop")]: 1 };
    // The shared mailbox itself could follow, which is the better advice.
    expect(explain(e, c, w, review(e, c, w).splits[0])).toBe("Moving shop to weekend 2 would save 5.0 access-days.");
    c.blackouts.push({ department: "Sales", weekend: 2 });
    expect(explain(e, c, w, review(e, c, w).splits[0])).toMatch(/may not move on weekend/);
  });
  it("remembers a keep-together promise", () => {
    const e = estate("ana x:Shared y:Shared bo", "ana>x:FullAccess:40 ana>y:FullAccess:64 bo>y:FullAccess:64");
    const c = config({ together: [[a("ana"), a("x")]] });
    const w = { [a("ana")]: 1, [a("x")]: 1, [a("y")]: 2, [a("bo")]: 2 };
    expect(explain(e, c, w, review(e, c, w).splits[0])).toBe("You keep ana together with x, so it stays on weekend 1.");
  });
  it("blames the full weekend", () => {
    const e = estate("a b c shop:Shared", "a>shop:FullAccess:60 b>shop:FullAccess:60 c>shop:FullAccess:30");
    const w = { [a("a")]: 1, [a("b")]: 1, [a("shop")]: 1, [a("c")]: 2 };
    expect(explain(e, config(), w, review(e, config(), w).splits[0])).toMatch(/^Weekend 1 is full \(2 people\)/);
  });
});

it("fills every weekend to the last place when there is no slack", () => {
  const names = Array.from({ length: 60 }, (_, i) => `p${i}`);
  const e = estate(names.join(" "), names.map((n, i) => `${n}>${names[(i * 7 + 1) % 60]}:Calendar:20`).join(" "));
  const c = config({ pilot: 4, later: 4, weekends: 15 });
  expect(review(e, c, solve(e, c).waves!).broken).toEqual([]);
});
