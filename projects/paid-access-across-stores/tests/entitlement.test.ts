import { describe, expect, it } from "vitest";
import { can, CURRENT_RULES, resolve } from "../src/shared/entitlement";
import { CUSTOMERS, NAMED, TODAY } from "../src/shared/data";
import { legacyPlan } from "../src/shared/legacy";
import { releaseCheck } from "../src/shared/release";

const events = (id: string) => CUSTOMERS.find((c) => c.id === id)!.events;

describe("one answer for every surface", () => {
  it("counts an iPhone purchase on the web, which the old web check missed", () => {
    expect(legacyPlan(events("C-101"), "web", TODAY)).toBe("free");
    expect(resolve(events("C-101"), TODAY).plan).toBe("pro");
  });

  it("holds access during a card retry, then drops it", () => {
    expect(resolve(events("C-102"), TODAY).plan).toBe("pro");
    expect(resolve(events("C-102"), "2026-07-01").plan).toBe("free");
  });

  it("keeps a refund final when an older renewal arrives after it", () => {
    expect(legacyPlan(events("C-103"), "web", TODAY)).toBe("pro");
    expect(resolve(events("C-103"), TODAY).plan).toBe("free");
  });

  it("gives the team seat after the personal plan is canceled", () => {
    const e = resolve(events("C-105"), TODAY);
    expect(e.plan).toBe("teams");
    expect(can(e, "team_directory")).toBe(true);
  });

  it("ignores duplicate and reordered delivery", () => {
    for (const c of CUSTOMERS) {
      const want = resolve(c.events, TODAY);
      expect(resolve([...c.events, ...c.events].reverse(), TODAY)).toEqual(want);
    }
    expect(NAMED).toHaveLength(5);
  });
});

describe("release check", () => {
  it("passes when nothing changes", () => {
    expect(releaseCheck(CUSTOMERS, CURRENT_RULES, TODAY)).toMatchObject({ verdict: "safe", lose: [], gain: [] });
  });

  it("holds a change that cuts off card retries", () => {
    const r = releaseCheck(CUSTOMERS, { ...CURRENT_RULES, graceDays: 0 }, TODAY);
    expect(r.verdict).toBe("hold");
    expect(r.lose.map((c) => c.customerId)).toContain("C-102");
  });
});
