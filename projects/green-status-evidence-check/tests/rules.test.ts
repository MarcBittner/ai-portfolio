import { describe, expect, it } from "vitest";
import { milestones } from "../src/data.js";
import { forecast, weeklyPoints } from "../src/forecast.js";
import { PlanError, checkPlan, smallestCut } from "../src/plan.js";
import { claims, evidence } from "../src/review.js";

const assessment = milestones.find((m) => m.id === "assessment")!;
const base = { changes: [], platformSlipped: false };
const slipped = { changes: [], platformSlipped: true };

describe("a green report against the records", () => {
  it("says a green team misses its window", () => {
    expect(assessment.reported.status).toBe("green");
    expect(forecast(assessment, base).verdict).toBe("miss");
  });
  it("agrees with a green team that really is on track", () => {
    expect(forecast(milestones.find((m) => m.id === "courses")!, base).verdict).toBe("on_track");
  });
  it("shows that the reported percentage counts tickets, not size", () => {
    const e = evidence(assessment);
    expect(e.percentByTickets).toBeGreaterThanOrEqual(80);
    expect(e.percentBySize).toBeLessThan(55);
  });
  it("is the same every time", () => {
    expect(forecast(assessment, base)).toEqual(forecast(assessment, base));
  });
  it("cannot finish platform-dependent work before the platform date", () => {
    const small = { ...assessment, items: assessment.items.filter((i) => i.platform) };
    expect(forecast(small, base).p50 > "2027-02-08").toBe(true);
  });
});

describe("claims", () => {
  const states = (id: string, slip = false) =>
    Object.fromEntries(claims(milestones.find((m) => m.id === id)!, slip).map((c) => [c.claim, c.state]));
  it("checks what was said and names what was left out", () => {
    expect(states("assessment")).toEqual({
      Progress: "fails", Scope: "left_out", Date: "fails", "Platform dependency": "holds", Quality: "left_out",
    });
    expect(states("assessment", true)["Platform dependency"]).toBe("fails");
  });
  it("raises nothing against a green team whose records agree", () => {
    expect(Object.values(states("courses")).filter((s) => s === "fails" || s === "left_out")).toEqual([]);
  });
  it("accepts a yellow report of a tight date and tests its catching-up claim", () => {
    expect(states("tutoring")).toMatchObject({ Date: "holds", Pace: "fails", Quality: "clear" });
  });
  it("puts no words in a team's mouth", () => {
    for (const m of milestones) for (const c of claims(m, false)) {
      if (c.said) expect(m.reported.said.toLowerCase()).toContain(c.said.toLowerCase());
      else expect(["clear", "left_out"]).toContain(c.state);
    }
  });
});

describe("the records", () => {
  it("give the same points by sprint as by week", () => {
    for (const m of milestones) {
      const w = weeklyPoints(m);
      expect(m.sprints.map((s) => s.delivered)).toEqual([w[0] + w[1], w[2] + w[3], w[4] + w[5], w[6] + w[7]]);
    }
  });
});

describe("cut rules", () => {
  it("refuses to defer a legal requirement", () => {
    expect(() => checkPlan(assessment, ["screen-reader"])).toThrow(expect.objectContaining({ status: 422 }));
  });
  it("refuses to defer work that kept work needs", () => {
    expect(() => checkPlan(assessment, ["district-report"])).toThrow(expect.objectContaining({ status: 409 }));
    expect(() => checkPlan(assessment, ["district-report", "report-export"])).not.toThrow();
  });
  it("refuses unknown items", () => {
    expect(() => checkPlan(assessment, ["nope"])).toThrow(PlanError);
  });
});

describe("smallest cut", () => {
  it("lands the window without touching locked work or the adaptive feature", () => {
    const cut = smallestCut(assessment, base)!;
    expect(cut.changes.length).toBeGreaterThan(0);
    expect(cut.changes).not.toContain("adaptive");
    expect(forecast(assessment, { ...base, changes: cut.changes }).verdict).toBe("on_track");
  });
  it("fails again when the platform date slips", () => {
    const cut = smallestCut(assessment, base)!;
    expect(forecast(assessment, { changes: cut.changes, platformSlipped: true }).verdict).not.toBe("on_track");
  });
  it("recovers by swapping to the version that does not need the platform", () => {
    const cut = smallestCut(assessment, slipped)!;
    expect(cut.changes).toContain("adaptive");
    expect(forecast(assessment, { ...slipped, changes: cut.changes }).verdict).toBe("on_track");
  });
  it("says so when no allowed cut is enough", () => {
    expect(smallestCut({ ...assessment, date: "2027-01-22" }, base)).toBeNull();
  });
});
