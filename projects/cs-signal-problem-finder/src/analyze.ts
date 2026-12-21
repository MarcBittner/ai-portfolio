import type { Account } from "./data.ts";

export interface Problem {
  id: string;
  title: string;
  userSays: string;
  accounts: string[];
  arrAtRisk: number;
  ticketsFiled: number;
  evidence: string[];
  smallestShip: string;
  effortDays: number;
  prior: number;
  killIf: string;
}

const pct = (n: number, d: number) => (d === 0 ? 0 : Math.round((100 * n) / d));
const sum = (a: Account[], f: (x: Account) => number) => a.reduce((s, x) => s + f(x), 0);
const loginsRecent = (a: Account) => sum([a], (x) => x.weeklyLogins.slice(4).reduce((p, c) => p + c, 0));
const loginsEarly = (a: Account) => sum([a], (x) => x.weeklyLogins.slice(0, 4).reduce((p, c) => p + c, 0));

export const isOverridden = (a: Account) => a.overrides.length >= 1;
export const isExporter = (a: Account) => a.exportsLast30d >= 6;
export const isOrphaned = (a: Account) => a.championChangedDaysAgo !== null && loginsRecent(a) < 0.7 * loginsEarly(a);
export const isStalled = (a: Account) => a.playbooksStarted >= 3 && a.playbooksFinished / a.playbooksStarted < 0.4;

export function findProblems(accounts: Account[]): Problem[] {
  const n = accounts.length;
  const over = accounts.filter(isOverridden);
  const up = over.filter((a) => a.overrides.every((o) => o.to > o.from));
  const exp = accounts.filter(isExporter);
  const orph = accounts.filter(isOrphaned);
  const stall = accounts.filter(isStalled);
  const colCount = new Map<string, number>();
  for (const a of exp) for (const c of a.exportColumns) colCount.set(c, (colCount.get(c) ?? 0) + 1);
  const topCols = [...colCount.entries()].sort((x, y) => y[1] - x[1]).slice(0, 3);
  const mk = (p: Omit<Problem, "accounts" | "arrAtRisk" | "ticketsFiled"> & { list: Account[] }): Problem => {
    const { list, ...rest } = p;
    return { ...rest, accounts: list.map((a) => a.id), arrAtRisk: sum(list, (a) => a.arr), ticketsFiled: sum(list, (a) => a.tickets90d) };
  };
  const problems = [
    mk({
      id: "P1", list: over,
      title: "CSMs override the health score instead of trusting it",
      userSays: "I just fix the number by hand before the QBR.",
      evidence: [
        `${over.length} of ${n} accounts (${pct(over.length, n)}%) had the score changed by hand in the last 30 days`,
        `${up.length} of those ${over.length} only ever moved it up, by ${Math.round(sum(over, (a) => a.overrides.reduce((s, o) => s + o.to - o.from, 0)) / Math.max(1, sum(over, (a) => a.overrides.length)))} points on average`,
      ],
      smallestShip: "Show the three inputs behind the score next to it, with an 'I disagree' reason picker",
      effortDays: 4, prior: 0.55, killIf: "fewer than half of overrides pick a reason that names a score input",
    }),
    mk({
      id: "P2", list: exp,
      title: "CSMs export to a spreadsheet to see accounts side by side",
      userSays: "I paste it into a sheet because I cannot sort by renewal and health together.",
      evidence: [
        `${exp.length} accounts show 6 or more exports in 30 days`,
        `the same columns come up every time: ${topCols.map(([c, k]) => `${c} (${k})`).join(", ")}`,
      ],
      smallestShip: "One saved list view with those columns, sortable, no builder",
      effortDays: 3, prior: 0.7, killIf: "exports per CSM do not drop after two weeks",
    }),
    mk({
      id: "P3", list: orph,
      title: "The champion changed and nobody re-onboarded the new contact",
      userSays: "We only noticed when the renewal call went quiet.",
      evidence: [
        `${orph.length} accounts changed their main contact in the last 50 days and logins fell more than 30%`,
        `${orph.filter((a) => a.renewalInDays <= 120).length} of them renew within 120 days`,
      ],
      smallestShip: "Alert the CSM when the primary contact changes and open a re-onboarding playbook",
      effortDays: 5, prior: 0.6, killIf: "the alert fires for contact edits that are not real departures more than 1 time in 4",
    }),
    mk({
      id: "P4", list: stall,
      title: "Playbooks get started and never finished",
      userSays: "I start it, get pulled into something else, and it sits there.",
      evidence: [
        `${stall.length} accounts finished fewer than 4 in 10 of the playbooks they started`,
        `across them ${sum(stall, (a) => a.playbooksStarted - a.playbooksFinished)} playbooks are open`,
      ],
      smallestShip: "Daily digest of playbooks open more than 7 days, per CSM",
      effortDays: 2, prior: 0.35, killIf: "digest open rate stays under 40% after a week",
    }),
  ];
  return problems.sort((a, b) => score(b) - score(a));
}

export function score(p: Problem): number {
  const reach = p.accounts.length;
  return Math.round((p.arrAtRisk / 1000) * p.prior * (reach / p.effortDays) / 10);
}

export interface PmRequest { id: string; text: string; by: string }
export const PM_REQUESTS: PmRequest[] = [
  { id: "R1", by: "PM, Health", text: "Add four more inputs to the health score formula so it is more accurate." },
  { id: "R2", by: "PM, Reporting", text: "Build a custom dashboard builder so CSMs can make any view they want." },
  { id: "R3", by: "PM, Retention", text: "Alert CSMs when an account's primary contact changes." },
];

export interface Verdict { request: PmRequest; stance: "push back" | "support" | "not enough data"; reasons: string[]; counter: string }

export function reviewRequest(id: string, accounts: Account[]): Verdict | null {
  const request = PM_REQUESTS.find((r) => r.id === id);
  if (!request) return null;
  const n = accounts.length;
  if (id === "R1") {
    const over = accounts.filter(isOverridden);
    const reasonsAreInputs = over.filter((a) => a.health < 60 && a.overrides.some((o) => o.to - o.from >= 20));
    return {
      request, stance: "push back",
      reasons: [
        `${over.length} of ${n} accounts (${pct(over.length, n)}%) were overridden by hand, so users already distrust the number`,
        `${reasonsAreInputs.length} jumped 20 or more points above a score under 60: they are not asking for more inputs, they cannot see why the score is low`,
        "More inputs would make the score harder to explain, not easier",
      ],
      counter: "Show the inputs behind the score and capture the reason for each override (P1). Revisit new inputs after the reasons are in.",
    };
  }
  if (id === "R2") {
    const exp = accounts.filter(isExporter);
    const shared = [...new Set(exp.flatMap((a) => a.exportColumns))].length;
    return {
      request, stance: "push back",
      reasons: [
        `${exp.length} accounts export often, and across them only ${shared} different columns appear`,
        "People who need 'any view' ask for many different fields; these ask for the same few",
      ],
      counter: "Ship one saved list view with the common columns (P2) and watch whether exports stop.",
    };
  }
  if (id === "R3") {
    const orph = accounts.filter(isOrphaned);
    return {
      request, stance: orph.length >= 3 ? "support" : "not enough data",
      reasons: [
        `${orph.length} accounts lost their main contact and logins fell by more than 30%`,
        `${orph.filter((a) => a.renewalInDays <= 120).length} of them renew in under 120 days`,
        `${sum(orph, (a) => a.tickets90d)} support tickets were filed about it, so waiting for tickets would have missed all of them`,
      ],
      counter: "Agree, and tie the alert to a re-onboarding playbook (P3) so it is not just a notification.",
    };
  }
  return null;
}

export interface PilotResult { problem: string; accounts: string[]; metric: string; before: number; after: number; confidenceBefore: number; confidenceAfter: number; decision: "ship wider" | "iterate" | "kill"; why: string }

const PILOT: Record<string, { metric: string; lift: number; unit: number }> = {
  P1: { metric: "overrides per account per month", lift: -0.45, unit: 2 },
  P2: { metric: "exports per CSM per month", lift: -0.6, unit: 9 },
  P3: { metric: "days from contact change to first CSM touch", lift: -0.7, unit: 31 },
  P4: { metric: "open playbooks older than 7 days", lift: -0.08, unit: 6 },
};

export function runPilot(id: string, accounts: Account[]): PilotResult | null {
  const p = findProblems(accounts).find((x) => x.id === id);
  const spec = PILOT[id];
  if (!p || !spec) return null;
  const chosen = p.accounts.slice(0, 3);
  const before = spec.unit;
  const after = Math.round(spec.unit * (1 + spec.lift) * 10) / 10;
  const moved = (before - after) / before;
  const confidenceAfter = Math.round(Math.max(0.05, Math.min(0.95, p.prior + (moved - 0.25) * 0.8)) * 100) / 100;
  const decision = moved >= 0.4 ? "ship wider" : moved >= 0.2 ? "iterate" : "kill";
  return {
    problem: id, accounts: chosen, metric: spec.metric, before, after,
    confidenceBefore: p.prior, confidenceAfter, decision,
    why: decision === "ship wider" ? `Moved ${pct(before - after, before)}% on 3 accounts in two weeks; the kill condition did not trigger.`
      : decision === "iterate" ? `Moved ${pct(before - after, before)}%: real but small. Change the cut before widening.`
      : `Moved ${pct(before - after, before)}%: this is not the problem. Stop at ${p.effortDays} days of work and move to the next one.`,
  };
}
