import { FindingClass, Severity } from "./types";

type Entry = "none" | "user" | "victim";
interface Profile {
  exposure: "internet" | "foothold";
  entry: Entry;
  impact: number;
  impactWhy: string;
  scanner: Severity;
}

const PROFILES: Record<FindingClass, Profile> = {
  "default-creds": { exposure: "internet", entry: "none", impact: 4, impactWhy: "administrator access", scanner: "Critical" },
  "public-bucket": { exposure: "internet", entry: "none", impact: 4, impactWhy: "a database dump anyone can download", scanner: "Critical" },
  "wildcard-iam": { exposure: "foothold", entry: "none", impact: 4, impactWhy: "full cloud control", scanner: "Critical" },
  "open-db-port": { exposure: "internet", entry: "user", impact: 3, impactWhy: "the customer database", scanner: "Critical" },
  idor: { exposure: "internet", entry: "user", impact: 3, impactWhy: "other customers' personal data", scanner: "Critical" },
  "llm-bola": { exposure: "internet", entry: "user", impact: 3, impactWhy: "other customers' personal data", scanner: "High" },
  "path-traversal": { exposure: "internet", entry: "none", impact: 2, impactWhy: "server files (no secrets seen)", scanner: "Critical" },
  "prompt-leak": { exposure: "internet", entry: "none", impact: 1, impactWhy: "an internal discount code", scanner: "High" },
  xss: { exposure: "internet", entry: "victim", impact: 1, impactWhy: "script in one visitor's session", scanner: "High" },
  "debug-exposure": { exposure: "internet", entry: "none", impact: 1, impactWhy: "a build number", scanner: "Medium" },
  "open-redirect": { exposure: "internet", entry: "victim", impact: 0, impactWhy: "no data, phishing help only", scanner: "Medium" },
};

export interface Triage { severity: Severity; scanner: Severity; score: number; reasons: string[] }

const REACH = { none: 3, user: 2, victim: 2 } as const;
const ENTRY_TEXT: Record<Entry, string> = {
  none: "reachable from the internet with no login",
  user: "reachable from the internet but needs a login",
  victim: "needs a victim to click a link",
};

export function band(score: number): Severity {
  return score >= 7 ? "Critical" : score >= 5 ? "High" : score >= 3 ? "Medium" : "Low";
}

export function triage(cls: FindingClass): Triage {
  const p = PROFILES[cls];
  const reach = p.exposure === "foothold" ? 1 : REACH[p.entry];
  const score = reach + p.impact;
  const severity = band(score);
  const reasons = [
    p.exposure === "foothold" ? "an attacker needs a foothold in the account first" : ENTRY_TEXT[p.entry],
    `what it exposes: ${p.impactWhy}`,
    `score ${reach} reach + ${p.impact} impact = ${score}`,
  ];
  if (p.scanner !== severity) reasons.push(`a class-only scanner would label this ${p.scanner}`);
  return { severity, scanner: p.scanner, score, reasons };
}
