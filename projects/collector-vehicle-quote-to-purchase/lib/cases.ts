import type { QuoteInput } from "./quote";
import type { ReadinessFacts } from "./readiness";
import type { TeamFacts } from "./team";

export const GUIDED_QUOTE_INPUT: QuoteInput = {
  vehicleId: "1994-porsche-911",
  agreedValue: 95000,
  annualMiles: 1500,
  garaged: true,
  driverAge: 47,
  yearsLicensed: 29,
  cleanRecord: true,
  priorInsurance: true,
  liability: "100/300",
  deductible: 500,
};

export function isoDatePlusDays(days: number, from: Date = new Date()): string {
  const d = new Date(from.getTime() + days * 24 * 3600 * 1000);
  return d.toISOString().slice(0, 10);
}

export const APPLICANT_PRESET = {
  fullName: "Jordan Avery",
  email: "jordan.avery@example.com",
  phone: "(555) 010-2244",
  garagingZip: "49684",
  lienholder: "",
};

const READY: ReadinessFacts = {
  change: {
    id: "CHG-2041",
    title: "Quote engine: agreed-value tier for modern collector cars",
    linesChanged: 260,
    coveragePct: 84,
    testsAdded: true,
    foreignReviewer: true,
    lintClean: true,
    docsUpdated: true,
    featureFlag: true,
    errorBudgetRemainingPct: 62,
  },
  operations: { runbookUpdated: true, rollbackPlan: true, onCallNamed: true, readinessProbe: true },
  observability: {
    structuredLogs: true,
    metrics: ["quote_latency_ms", "purchase_error_rate", "checkout_drop_off_rate"],
    traces: true,
    alertThreshold: true,
    piiRedactedInLogs: true,
  },
  security: { oidcPkce: true, tokenTtlMinutes: 10, csrfProtection: true, encryptionInTransit: true, encryptionAtRest: true, criticalVulnerabilities: 0 },
  deployment: { imageTag: "quote-web:2026.12.1", resourceLimitsSet: true, canaryPct: 10, autoRollback: true },
};

function ready(over: { change?: Partial<ReadinessFacts["change"]>; operations?: Partial<ReadinessFacts["operations"]>; observability?: Partial<ReadinessFacts["observability"]>; security?: Partial<ReadinessFacts["security"]>; deployment?: Partial<ReadinessFacts["deployment"]> }): ReadinessFacts {
  return {
    change: { ...READY.change, ...over.change },
    operations: { ...READY.operations, ...over.operations },
    observability: { ...READY.observability, ...over.observability },
    security: { ...READY.security, ...over.security },
    deployment: { ...READY.deployment, ...over.deployment },
  };
}

export type ReadinessCase = { key: string; label: string; facts: ReadinessFacts };

export const READINESS_CASES: ReadinessCase[] = [
  { key: "ready", label: "Ready to ship", facts: READY },
  { key: "no-rollback", label: "No rollback plan", facts: ready({ change: { id: "CHG-2044", title: "Add monthly payment plan to the purchase page" }, operations: { rollbackPlan: false } }) },
  { key: "long-token", label: "Token lifetime 24 hours", facts: ready({ change: { id: "CHG-2047", title: "Single sign-on token refresh" }, security: { tokenTtlMinutes: 1440 } }) },
  { key: "latest-image", label: ":latest image, no canary", facts: ready({ change: { id: "CHG-2049", title: "Container base image bump" }, deployment: { imageTag: "quote-web:latest", canaryPct: 0 } }) },
  { key: "coverage-unmeasured", label: "Coverage not measured", facts: ready({ change: { id: "CHG-2051", title: "Legacy rating table cleanup", coveragePct: null } }) },
];

const HEALTHY_TEAM: TeamFacts = {
  quarter: "Q1 2027",
  team: {
    engineers: 6,
    openRoles: 1,
    hiringPanelCovered: true,
    onboardingRampWeeks: 6,
    rampTargetWeeks: 6,
    oneOnOneGapEngineers: 0,
    growthPlansCurrent: 6,
    teamHealthScore: 78,
    onCallPagesPerMonth: 9,
    focusTimePct: 56,
    meetingHoursPerWeek: 11,
  },
  capacity: { newFeaturesPct: 55, techImprovementsPct: 20, learningPct: 12, supportPct: 13 },
  plan: { plannedPoints: 48, capacityPoints: 60 },
};

function team(over: { team?: Partial<TeamFacts["team"]>; capacity?: Partial<TeamFacts["capacity"]>; plan?: Partial<TeamFacts["plan"]> }): TeamFacts {
  return {
    quarter: HEALTHY_TEAM.quarter,
    team: { ...HEALTHY_TEAM.team, ...over.team },
    capacity: { ...HEALTHY_TEAM.capacity, ...over.capacity },
    plan: { ...HEALTHY_TEAM.plan, ...over.plan },
  };
}

export type TeamCase = { key: string; label: string; facts: TeamFacts };

export const TEAM_CASES: TeamCase[] = [
  { key: "balanced", label: "Balanced quarter", facts: HEALTHY_TEAM },
  { key: "over-allocated", label: "Over-allocated quarter", facts: team({ capacity: { newFeaturesPct: 70, techImprovementsPct: 20, learningPct: 10, supportPct: 15 }, plan: { plannedPoints: 58 } }) },
  { key: "no-learning", label: "No learning time", facts: team({ capacity: { newFeaturesPct: 62, techImprovementsPct: 22, learningPct: 4, supportPct: 12 } }) },
  { key: "oncall-overload", label: "On-call overload", facts: team({ team: { onCallPagesPerMonth: 28, teamHealthScore: 64 } }) },
  { key: "health-unmeasured", label: "Team health not measured", facts: team({ team: { teamHealthScore: null } }) },
];
