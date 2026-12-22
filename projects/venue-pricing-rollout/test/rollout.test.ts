import type { AddressInfo } from "node:net";
import { describe, expect, it } from "vitest";
import { Rollout } from "../src/rollout.js";
import { app } from "../src/server.js";
import type { Settings } from "../src/types.js";

const FIXED: Partial<Settings> = { cancelled: "free", holds: "skip", promos: "keep" };
const view = (r: Rollout, id: string) => r.state().customers.find((c) => c.id === id)!;
const passing = (r: Rollout, id: string) => view(r, id).plan!.checks.filter((c) => c.ok).length;

function liveStudio() {
  const r = new Rollout();
  r.setSettings("studio", { ...FIXED, priceUnit: "cents" });
  r.dryRun("studio");
  r.goLive("studio");
  return r;
}

describe("go-live gate", () => {
  it("fails the first-draft connection and refuses to publish", () => {
    const r = new Rollout();
    r.dryRun("studio");
    expect(passing(r, "studio")).toBeLessThan(2);
    expect(() => r.goLive("studio")).toThrow(/checks|dry run/i);
  });

  it("passes once the settings match the booking system", () => {
    const r = new Rollout();
    r.setSettings("studio", { ...FIXED, priceUnit: "cents" });
    r.dryRun("studio");
    const plan = view(r, "studio").plan!;
    expect(plan.passed).toBe(true);
    expect(plan.duplicates).toBe(1);
    for (const q of plan.quotes) {
      expect(q.price).toBeGreaterThanOrEqual(16);
      expect(q.price).toBeLessThanOrEqual(32);
      expect(Math.abs(q.price - q.was)).toBeLessThanOrEqual(Math.ceil(q.was * 0.2));
    }
    expect(plan.quotes.some((q) => q.starts === "2027-01-08T12:00")).toBe(false);
    expect(plan.quotes.some((q) => q.starts === "2027-01-06T18:00")).toBe(false);
  });
});

describe("publish", () => {
  it("writes in the system's own unit, once, and rolls back", () => {
    const r = liveStudio();
    const after = view(r, "studio").sample.map((row) => row.drop_in_cents);
    expect(after.every((v) => Number(v) >= 1600)).toBe(true);
    r.goLive("studio");
    expect(view(r, "studio").log[0]).toContain("0 prices written");
    r.rollBack("studio");
    expect(view(r, "studio").sample.map((row) => row.drop_in_cents)).not.toEqual(after);
  });

  it("carries the playbook to the next customer but not its price column", () => {
    const r = liveStudio();
    r.savePlaybook("studio");
    r.applyPlaybook("hall");
    r.dryRun("hall");
    expect(passing(r, "hall")).toBe(4);
    r.setSettings("hall", { priceColumn: "ListRate", priceUnit: "dollars" });
    r.dryRun("hall");
    expect(view(r, "hall").plan!.passed).toBe(true);
  });
});

describe("http", () => {
  it("serves health and rejects a bad setting", async () => {
    const server = app().listen(0);
    const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
    expect((await fetch(`${base}/health`)).status).toBe(200);
    const bad = await fetch(`${base}/api/settings/studio`, { method: "POST", body: '{"priceUnit":"yen"}' });
    expect(bad.status).toBe(400);
    expect((await fetch(`${base}/..%2f..%2fpackage.json`)).status).toBe(404);
    server.close();
  });
});
