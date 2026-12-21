export type Kind = "broker_listing" | "breached_credential" | "exposed_home_address" | "phishing_domain" | "device_malware";
export type Severity = "low" | "medium" | "high" | "critical";
export type Route = "notify-now" | "takedown-queue" | "weekly-digest";

export interface Signal {
  kind: Kind;
  value: string;
  source: string;
  familyMember?: boolean;
  financialAccount?: boolean;
}

export interface Verdict {
  score: number;
  severity: Severity;
  route: Route;
  reasons: string[];
}

const BASE: Record<Kind, number> = {
  broker_listing: 25,
  breached_credential: 55,
  exposed_home_address: 60,
  phishing_domain: 45,
  device_malware: 80,
};

export const KINDS = Object.keys(BASE) as Kind[];

export function classify(s: Signal, priorSightings = 0): Verdict {
  const reasons = [`${s.kind.replace(/_/g, " ")} base ${BASE[s.kind]}`];
  let score = BASE[s.kind];
  if (s.financialAccount) { score += 20; reasons.push("touches a financial account +20"); }
  if (s.familyMember) { score += 10; reasons.push("family member affected +10"); }
  if (priorSightings > 0) { score += 15; reasons.push(`seen ${priorSightings} time(s) before +15`); }
  score = Math.min(score, 100);
  const severity: Severity = score >= 85 ? "critical" : score >= 65 ? "high" : score >= 40 ? "medium" : "low";
  const route: Route = severity === "critical" ? "notify-now" : severity === "high" ? "takedown-queue" : "weekly-digest";
  return { score, severity, route, reasons };
}
