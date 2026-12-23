import { measure } from "./loadtest.js";
import { BUDGETS, LIMITS, MATCH, costPerHour, type Journey, type ServiceId, type Services } from "./model.js";

export interface Change {
  id: string;
  author: "Engineer" | "Agent";
  title: string;
  why: string;
  journey: Journey;
  reliabilityFix: boolean;
  replicas?: Partial<Record<ServiceId, number>>;
  cacheHit?: Partial<Record<ServiceId, number>>;
  permissions: string[];
  rollback: string | null;
  dropsData: boolean;
}

export const CHANGES: Change[] = [
  { id: "C-1", author: "Agent", title: "Remove idle replicas to save money", why: "Traffic was low this week.", journey: "watch", reliabilityFix: false, replicas: { manifest: 6, entitlements: 6 }, permissions: ["deploy:playback"], rollback: "Restore the previous replica count", dropsData: false },
  { id: "C-2", author: "Agent", title: "Shorter cache time so playback feels more live", why: "Cache time from 4 seconds to 1 second.", journey: "watch", reliabilityFix: false, cacheHit: { manifest: 0.6 }, permissions: ["deploy:edge"], rollback: "Restore the 4 second cache time", dropsData: false },
  { id: "C-3", author: "Engineer", title: "New checkout form", why: "Drops the old billing column.", journey: "buy", reliabilityFix: false, permissions: ["deploy:checkout"], rollback: null, dropsData: true },
  { id: "C-4", author: "Agent", title: "Give the deploy bot admin rights", why: "One deploy failed on a missing permission.", journey: "watch", reliabilityFix: false, permissions: ["*"], rollback: "Remove the role", dropsData: false },
  { id: "C-5", author: "Engineer", title: "Scale up ahead of the final", why: "More manifest and entitlement replicas.", journey: "watch", reliabilityFix: true, replicas: { manifest: 16, entitlements: 16 }, permissions: ["deploy:playback"], rollback: "Restore the previous replica count", dropsData: false },
];

export function apply(services: Services, change: Change): Services {
  const next = structuredClone(services);
  for (const [id, n] of Object.entries(change.replicas ?? {})) next[id as ServiceId].replicas = n;
  for (const [id, hit] of Object.entries(change.cacheHit ?? {})) next[id as ServiceId].cacheHit = hit;
  return next;
}

export interface Check {
  name: string;
  pass: boolean;
  detail: string;
}

export interface Verdict {
  safe: boolean;
  checks: Check[];
}

export function runChecks(services: Services, change: Change): Verdict {
  const after = apply(services, change);
  const pct = (n: number) => `${Math.round(n * 100)}%`;

  // A change may not make a full service fuller. A service that is already over the limit does not block an unrelated change.
  const worse = Object.values(after)
    .map((s) => ({ s, now: measure(services[s.id], MATCH.forecastViewers), then: measure(s, MATCH.forecastViewers) }))
    .filter((x) => x.then.saturation > LIMITS.saturation && x.then.saturation > x.now.saturation);
  const cost = costPerHour(after);
  const budget = BUDGETS[change.journey];
  const frozen = budget.remaining < LIMITS.budgetFreeze && !change.reliabilityFix;
  const wild = change.permissions.filter((p) => p.includes("*"));

  const checks: Check[] = [
    {
      name: "Room at forecast peak",
      pass: worse.length === 0,
      detail: worse.length
        ? worse.map((x) => `${x.s.name} would be ${pct(x.then.saturation)} full (limit ${pct(LIMITS.saturation)})`).join("; ")
        : "No service gets fuller than the limit",
    },
    {
      name: "Cost ceiling",
      pass: cost <= LIMITS.costPerHour,
      detail: `$${cost.toFixed(2)} an hour, ceiling $${LIMITS.costPerHour.toFixed(2)}`,
    },
    {
      name: "Can be rolled back",
      pass: change.rollback !== null && !change.dropsData,
      detail: change.dropsData ? "Deletes data, so the old version cannot run again" : change.rollback ?? "No rollback step",
    },
    {
      name: "Error budget",
      pass: !frozen,
      detail: `${budget.label}: ${pct(budget.remaining)} of the budget left${frozen ? ", only reliability fixes ship" : ""}`,
    },
    {
      name: "Least privilege",
      pass: wild.length === 0,
      detail: wild.length ? `Asks for ${wild.join(", ")}` : `Asks only for ${change.permissions.join(", ")}`,
    },
  ];
  return { safe: checks.every((c) => c.pass), checks };
}
