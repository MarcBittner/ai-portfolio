export type TeamStatus = "pass" | "fail" | "missing";
export type TeamVerdict = "ON-TRACK" | "REVISE" | "NEEDS-INFO";
export type TeamRuleResult = { id: string; area: string; title: string; status: TeamStatus; detail: string };

export type TeamResult = {
  quarter: string;
  verdict: TeamVerdict;
  counts: { pass: number; fail: number; missing: number };
  results: TeamRuleResult[];
  failed: TeamRuleResult[];
  missing: TeamRuleResult[];
  passed: TeamRuleResult[];
};

export type TeamFacts = {
  quarter: string;
  team: {
    engineers: number | null;
    openRoles: number | null;
    hiringPanelCovered: boolean | null;
    onboardingRampWeeks: number | null;
    rampTargetWeeks: number | null;
    oneOnOneGapEngineers: number | null;
    growthPlansCurrent: number | null;
    teamHealthScore: number | null;
    onCallPagesPerMonth: number | null;
    focusTimePct: number | null;
    meetingHoursPerWeek: number | null;
  };
  capacity: {
    newFeaturesPct: number | null;
    techImprovementsPct: number | null;
    learningPct: number | null;
    supportPct: number | null;
  };
  plan: {
    plannedPoints: number | null;
    capacityPoints: number | null;
  };
};

type Outcome = { status: TeamStatus; detail: string };
type Rule = { id: string; area: string; title: string; evaluate: (f: Record<string, Record<string, unknown>>) => Outcome };

const MISSING: Outcome = { status: "missing", detail: "not measured or not provided" };
const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const isBool = (v: unknown): v is boolean => typeof v === "boolean";

function bool(v: unknown, passDetail: string, failDetail: string): Outcome {
  if (!isBool(v)) return MISSING;
  return { status: v ? "pass" : "fail", detail: v ? passDetail : failDetail };
}

function maxRule(v: unknown, max: number, unit: string, label: string): Outcome {
  if (!isNum(v)) return MISSING;
  return { status: v <= max ? "pass" : "fail", detail: `${label} is ${v}${unit} (limit ${max}${unit})` };
}

function minRule(v: unknown, min: number, unit: string, label: string): Outcome {
  if (!isNum(v)) return MISSING;
  return { status: v >= min ? "pass" : "fail", detail: `${label} is ${v}${unit} (floor ${min}${unit})` };
}

const RULES: Rule[] = [
  // Capacity and quarterly planning
  {
    id: "CAP-01", area: "quarterly planning", title: "Quarterly capacity allocated 95-100%", evaluate: (f) => {
      const parts = [f.capacity.newFeaturesPct, f.capacity.techImprovementsPct, f.capacity.learningPct, f.capacity.supportPct];
      if (parts.some((p) => !isNum(p))) return MISSING;
      const sum = (parts as number[]).reduce((a, b) => a + b, 0);
      return { status: sum >= 95 && sum <= 100 ? "pass" : "fail", detail: `allocated ${sum}% of capacity (target 95-100%)` };
    },
  },
  { id: "CAP-02", area: "quarterly planning", title: "Learning and development protected (at least 10%)", evaluate: (f) => minRule(f.capacity.learningPct, 10, "%", "learning and development share") },
  { id: "CAP-03", area: "quarterly planning", title: "Technical and process improvements funded (at least 10%)", evaluate: (f) => minRule(f.capacity.techImprovementsPct, 10, "%", "technical and process improvement share") },
  { id: "CAP-04", area: "quarterly planning", title: "New feature load at or under 70%", evaluate: (f) => maxRule(f.capacity.newFeaturesPct, 70, "%", "new feature share") },
  {
    id: "PLAN-01", area: "quarterly planning", title: "Quarterly goals fit capacity with a 15% buffer", evaluate: (f) => {
      const planned = f.plan.plannedPoints;
      const cap = f.plan.capacityPoints;
      if (!isNum(planned) || !isNum(cap)) return MISSING;
      if (cap <= 0) return { status: "fail", detail: "capacity points must be positive" };
      const limit = Math.floor(cap * 0.85);
      return { status: planned <= limit ? "pass" : "fail", detail: `${planned} planned points against ${cap} capacity points (limit ${limit} at 85%)` };
    },
  },
  // Hiring and onboarding
  {
    id: "HIRE-01", area: "hiring", title: "Open roles have an interview panel and leveling guide", evaluate: (f) => {
      const open = f.team.openRoles;
      if (!isNum(open)) return MISSING;
      if (open === 0) return { status: "pass", detail: "no open roles this quarter" };
      return bool(f.team.hiringPanelCovered, `panel and leveling guide ready for ${open} open role${open === 1 ? "" : "s"}`, `no panel or leveling guide for ${open} open role${open === 1 ? "" : "s"}`);
    },
  },
  {
    id: "RAMP-01", area: "hiring", title: "Onboarding ramp within target", evaluate: (f) => {
      const ramp = f.team.onboardingRampWeeks;
      const target = f.team.rampTargetWeeks;
      if (!isNum(ramp) || !isNum(target)) return MISSING;
      return { status: ramp <= target ? "pass" : "fail", detail: `onboarding ramp is ${ramp} weeks (target ${target} weeks)` };
    },
  },
  // Coaching and growth
  {
    id: "COACH-01", area: "coaching", title: "Every engineer has a 1:1 at least every two weeks", evaluate: (f) => {
      const gaps = f.team.oneOnOneGapEngineers;
      if (!isNum(gaps)) return MISSING;
      return gaps === 0 ? { status: "pass", detail: "no 1:1 gaps in the last two weeks" } : { status: "fail", detail: `${gaps} engineer${gaps === 1 ? "" : "s"} without a 1:1 in two weeks` };
    },
  },
  {
    id: "GROWTH-01", area: "coaching", title: "Growth plans current for at least 80% of engineers", evaluate: (f) => {
      const current = f.team.growthPlansCurrent;
      const count = f.team.engineers;
      if (!isNum(current) || !isNum(count) || count <= 0) return MISSING;
      const pct = Math.round((current / count) * 100);
      return { status: current / count >= 0.8 ? "pass" : "fail", detail: `${current} of ${count} engineers have a current growth plan (${pct}%, floor 80%)` };
    },
  },
  // Team health and load
  { id: "HEALTH-01", area: "team health", title: "Team-health score at or above 70", evaluate: (f) => minRule(f.team.teamHealthScore, 70, " / 100", "team-health score") },
  {
    id: "LOAD-01", area: "team health", title: "On-call pages at or under two per engineer a month", evaluate: (f) => {
      const pages = f.team.onCallPagesPerMonth;
      const count = f.team.engineers;
      if (!isNum(pages) || !isNum(count) || count <= 0) return MISSING;
      const limit = 2 * count;
      return { status: pages <= limit ? "pass" : "fail", detail: `${pages} pages a month across ${count} engineers (limit ${limit})` };
    },
  },
  { id: "LOAD-02", area: "team health", title: "Focus time at or above 50%", evaluate: (f) => minRule(f.team.focusTimePct, 50, "%", "focus time") },
  { id: "LOAD-03", area: "team health", title: "Meeting load at or under 15 hours a week", evaluate: (f) => maxRule(f.team.meetingHoursPerWeek, 15, " h", "meeting load") },
  { id: "SPAN-01", area: "team health", title: "Team size within the manager span of eight", evaluate: (f) => maxRule(f.team.engineers, 8, " engineers", "team size") },
];

function section(facts: Record<string, unknown>, name: string): Record<string, unknown> {
  const s = facts[name];
  return s && typeof s === "object" ? (s as Record<string, unknown>) : {};
}

export function runTeamPlan(raw: unknown): TeamResult {
  const top = raw && typeof raw === "object" ? (raw as Record<string, unknown>) : {};
  const f: Record<string, Record<string, unknown>> = {
    team: section(top, "team"),
    capacity: section(top, "capacity"),
    plan: section(top, "plan"),
  };
  const results: TeamRuleResult[] = RULES.map((r) => {
    const out = r.evaluate(f);
    return { id: r.id, area: r.area, title: r.title, status: out.status, detail: out.detail };
  });
  const failed = results.filter((r) => r.status === "fail");
  const missing = results.filter((r) => r.status === "missing");
  const passed = results.filter((r) => r.status === "pass");
  const verdict: TeamVerdict = failed.length ? "REVISE" : missing.length ? "NEEDS-INFO" : "ON-TRACK";
  return {
    quarter: typeof top.quarter === "string" ? top.quarter : "Next quarter",
    verdict,
    counts: { pass: passed.length, fail: failed.length, missing: missing.length },
    results,
    failed,
    missing,
    passed,
  };
}
