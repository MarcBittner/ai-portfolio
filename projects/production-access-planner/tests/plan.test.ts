import { describe, expect, it } from "vitest";
import { parseOptions } from "../src/api";
import { plan, unusual } from "../src/plan";
import { buildWorld } from "../src/world";

const world = buildWorld();
const run = (window = 60, budget = 15, onRequest: string[] = []) => plan(world, { window, budget, onRequest });

describe("plan", () => {
  it("reports rare legitimate work as blocked instead of hiding it", () => {
    const broken = run().broken.map((e) => `${e.person}:${e.perm}`);
    expect(broken).toContain("gus:db.export");
    expect(broken).toContain("cy:cloud.secrets");
  });

  it("clears routine breakage when those grants go on request, and still refuses unusual ones", () => {
    const keys = run().broken.map((e) => `${e.person}:${e.perm}`);
    const after = run(60, 15, keys);
    expect(after.broken).toEqual([]);
    expect(after.stopped.length).toBeGreaterThanOrEqual(run().stopped.length);
  });

  it("does not learn access from an unusual event", () => {
    expect(run().stopped.map((e) => e.what)).toContain("Read the payments API key");
  });

  it("breaks more work when it learns from less history", () => {
    expect(run(14).broken.length).toBeGreaterThan(run(60).broken.length);
  });

  it("spends no more than the days available, best ratio first", () => {
    const p = run(60, 3);
    expect(p.daysSpent).toBeLessThanOrEqual(3);
    expect(p.changes[0].chosen).toBe(true);
    expect(run(60, 0).summary.grantsAfter).toBe(run(60, 0).summary.grants);
  });

  it("writes SQL only for removed database access", () => {
    expect(run(60, 0).sql).toBe("");
    expect(run().sql).toContain("REVOKE INSERT, UPDATE, DELETE ON ledger_entries FROM cy;");
  });

  it("flags a night-time payout change without a ticket, not a ticketed outage repair", () => {
    const at = (what: string) => unusual(world, world.events.find((e) => e.what.startsWith(what))!);
    expect(at("Changed a payout account")).not.toEqual([]);
    expect(at("Reversed a double-posted")).toEqual([]);
  });

  it("rejects options outside the offered range", () => {
    expect(parseOptions(new URLSearchParams("window=7"))).toBeNull();
    expect(parseOptions(new URLSearchParams("budget=abc"))).toBeNull();
  });
});
