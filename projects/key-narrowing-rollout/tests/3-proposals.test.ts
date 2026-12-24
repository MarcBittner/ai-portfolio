import * as fc from "fast-check";
import { beforeAll, describe, expect, it } from "vitest";
import { covers, type Grant } from "../src/grants.ts";
import { analyseKey, type KeyAnalysis } from "../src/evidence.ts";
import { LIST_LINE, linePrice, priceOf, proposeAction, type Used } from "../src/propose.ts";
import { KEYS } from "../src/callers/programs.ts";
import { seededHistory, START_MS } from "./pg.ts";
import expected from "./expected.json" with { type: "json" };

const DAY = 86_400_000;
type Hand = { action: string; kind: string; resources?: string[]; range?: [string, number, number] };
const spell = (g: Hand): Grant => ({
  action: g.action, kind: g.kind as Grant["kind"],
  resources: g.resources ?? Array.from({ length: Number(g.range![2]) - Number(g.range![1]) + 1 }, (_, i) => `${g.range![0]}${g.range![1] + i}`),
});

describe("3. the smallest set", () => {
  let all: Record<string, KeyAnalysis>;
  beforeAll(async () => {
    const h = await seededHistory();
    all = Object.fromEntries(KEYS.map((k) => [k, analyseKey(k, h.usage.filter((u) => u.key === k), h.universe)]));
  }, START_MS);

  it.each(Object.entries(expected.keys))("%s gets the set written by hand", (key, want) => {
    const got = all[key]!;
    expect(got.couldDo).toBe(expected.couldDo);
    expect(got.proposal.map(({ action, kind, resources }) => ({ action, kind, resources }))).toEqual((want.grants as unknown as Hand[]).map(spell));
    expect(got.advice).toBe(want.advice);
    expect(got.offers.map((o) => `${o.grant.action} ${o.grant.resources[0]}`)).toEqual("offers" in want ? want.offers : []);
    if ("agents" in want) expect(got.agents.map((a) => a.name).sort()).toEqual(want.agents);
  });

  /** Every way to choose wide permissions, tried without any of the shortcuts of the search. */
  const best = (used: string[], existing: string[]) => {
    const wide: Grant[] = [{ action: "a", kind: "all", resources: ["*"] },
      ...[...new Set(used.map((r) => r.slice(0, r.lastIndexOf("/") + 1)))].map((p): Grant => ({ action: "a", kind: "environment", resources: [p] }))];
    let min = Infinity;
    for (let m = 0; m < 2 ** wide.length; m++) {
      const pick = wide.filter((_, i) => m & (1 << i));
      const has = (r: string) => pick.some((g) => covers(g, "a", r));
      const waste = existing.filter((r) => has(r) && !used.includes(r)).length;
      const names = used.filter((r) => !has(r)).length;
      min = Math.min(min, waste + linePrice * (pick.length + Math.ceil(names / LIST_LINE)));
    }
    return min;
  };
  const name = fc.tuple(fc.constantFrom("g", "h"), fc.constantFrom("p", "s", "d"), fc.constantFrom("a", "b", "c", "d", "e")).map((t) => t.join("/"));

  it("on small random histories it is as good as trying every set, and covers every call", () => {
    fc.assert(fc.property(fc.uniqueArray(name, { minLength: 1, maxLength: 14 }), fc.uniqueArray(name, { maxLength: 30 }), (used, rest) => {
      const existing = [...new Set([...used, ...rest])];
      const seen: Used[] = used.map((resource) => ({ resource, firstSeen: 0, group: resource.slice(0, resource.lastIndexOf("/") + 1) }));
      const r = proposeAction("a", seen, existing, { end: 90 * DAY });
      expect(r.search).toBe("exact");
      for (const u of used) expect(r.grants.some((g) => covers(g, "a", u))).toBe(true);
      expect(priceOf(r.grants, used, existing)).toBeCloseTo(best(used, existing), 9);
    }), { numRuns: 400 });
  });

  it("above the limit it is greedy, says so, and still covers every call", () => {
    const used = Array.from({ length: 40 }, (_, i) => ["a", "b", "c", "d", "e"].map((p) => `g/e${i}/${p}`)).flat();
    const r = proposeAction("a", used.map((resource) => ({ resource, firstSeen: 0, group: resource.slice(0, resource.lastIndexOf("/") + 1) })), [...used, "g/x/a", "g/y/a", ...Array.from({ length: 30 }, (_, i) => `h/${i}/a`)], { end: 0 });
    expect(r.search).toBe("greedy");
    for (const u of used) expect(r.grants.some((g) => covers(g, "a", u))).toBe(true);
  });

  it("a long list never buys the right to touch what was not used", () => {
    const used = Array.from({ length: 900 }, (_, i): Used => ({ resource: `shop/pr-${i}`, firstSeen: 0, group: null }));
    const r = proposeAction("environment.delete", used, ["shop/prod"], { end: 90 * DAY });
    expect(r.grants.some((g) => covers(g, "environment.delete", "shop/prod"))).toBe(false);
  });

  it("a prefix needs three names, one of them new in the last 30 days", () => {
    const at = (resource: string, day: number): Used => ({ resource, firstSeen: day * DAY, group: null });
    const offer = (...u: Used[]) => proposeAction("a", u, [], { end: 90 * DAY }).offers.map((o) => o.grant.resources[0]);
    expect(offer(at("g/pr-1", 1), at("g/pr-2", 80))).toEqual([]);
    expect(offer(at("g/pr-1", 1), at("g/pr-2", 2), at("g/pr-3", 3))).toEqual([]);
    expect(offer(at("g/pr-1", 1), at("g/pr-2", 2), at("g/pr-3", 61))).toEqual(["g/pr-"]);
  });

  it("a prefix is never taken by itself, and says what it adds", () => {
    const used = [1, 2, 3].map((n): Used => ({ resource: `g/pr-${n}`, firstSeen: 89 * DAY, group: null }));
    const r = proposeAction("a", used, ["g/pr-1", "g/pr-7", "g/prod"], { end: 90 * DAY });
    expect(r.grants.map((g) => g.kind)).toEqual(["list"]);
    expect(r.offers[0]).toMatchObject({ adds: ["g/pr-7"], notIn: ["g/prod"] });
  });
});
