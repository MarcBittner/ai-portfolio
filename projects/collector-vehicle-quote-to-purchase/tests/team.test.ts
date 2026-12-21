import { runTeamPlan } from "@/lib/team";
import { TEAM_CASES } from "@/lib/cases";

const byKey = (k: string) => TEAM_CASES.find((c) => c.key === k)!.facts;

describe("team health and quarterly plan", () => {
  it("passes a balanced quarter", () => {
    const r = runTeamPlan(byKey("balanced"));
    expect(r.verdict).toBe("ON-TRACK");
    expect(r.failed).toEqual([]);
    expect(r.missing).toEqual([]);
    expect(r.counts.pass).toBe(14);
  });

  it("asks to revise an over-allocated quarter", () => {
    const r = runTeamPlan(byKey("over-allocated"));
    expect(r.verdict).toBe("REVISE");
    expect(r.failed.map((x) => x.id).sort()).toEqual(["CAP-01", "PLAN-01"]);
  });

  it("asks to revise when learning time is cut", () => {
    const r = runTeamPlan(byKey("no-learning"));
    expect(r.verdict).toBe("REVISE");
    expect(r.failed.map((x) => x.id)).toEqual(["CAP-02"]);
  });

  it("asks to revise on on-call overload and low team health", () => {
    const r = runTeamPlan(byKey("oncall-overload"));
    expect(r.verdict).toBe("REVISE");
    expect(r.failed.map((x) => x.id).sort()).toEqual(["HEALTH-01", "LOAD-01"]);
  });

  it("abstains when team health is not measured", () => {
    const r = runTeamPlan(byKey("health-unmeasured"));
    expect(r.verdict).toBe("NEEDS-INFO");
    expect(r.missing.map((x) => x.id)).toEqual(["HEALTH-01"]);
  });

  it("passes hiring when there are no open roles and blocks when a panel is missing", () => {
    const none = runTeamPlan({ ...byKey("balanced"), team: { ...byKey("balanced").team, openRoles: 0, hiringPanelCovered: null } });
    expect(none.failed.map((x) => x.id)).not.toContain("HIRE-01");
    const gap = runTeamPlan({ ...byKey("balanced"), team: { ...byKey("balanced").team, openRoles: 2, hiringPanelCovered: false } });
    expect(gap.verdict).toBe("REVISE");
    expect(gap.failed.map((x) => x.id)).toEqual(["HIRE-01"]);
  });

  it("checks ramp, growth plans and span", () => {
    const r = runTeamPlan({ team: { engineers: 10, onboardingRampWeeks: 10, rampTargetWeeks: 6, growthPlansCurrent: 5, openRoles: 0 } });
    expect(r.failed.map((x) => x.id).sort()).toEqual(["GROWTH-01", "RAMP-01", "SPAN-01"]);
  });
});
