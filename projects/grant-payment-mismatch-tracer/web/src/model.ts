export type Grant = {
  id: string; name: string; awarded: number; scheduled: number; posted: number; reported: number; brokenAt: string | null;
};
export type FixInfo = { key: string; boundary: string; title: string; decision: string; why: string; cost: string };
export type Overview = {
  fiscalYear: number; grants: Grant[]; fixes: FixInfo[]; sql: string;
  ownChecks: { service: string; rule: string; passed: boolean }[];
};
export type Trace = {
  grant: Grant; causes: { text: string; fix: string }[];
  log: { service: string; text: string }[];
};
export type Stress = { runs: number; matched: number; firstFailedRun: number | null; firstFailedGrants: string[] };

export const HOPS = [
  { key: "awarded", label: "Awarded", service: "Awards" },
  { key: "scheduled", label: "Scheduled", service: "Payments" },
  { key: "posted", label: "Posted", service: "Finance" },
  { key: "reported", label: "Reported", service: "Reporting" },
] as const;

const list = (names: string[]) => names.join(", ").replace(/, ([^,]+)$/, " and $1");

export const ownCheckNote = (checks: Overview["ownChecks"]) => {
  const has = checks.map((c) => c.service);
  const none = HOPS.map((h) => h.service as string).filter((s) => !has.includes(s));
  return `${list(has)} each ${checks.every((c) => c.passed) ? "pass" : "run"} their own check. ${list(none)} has none.`;
};

export const money = (cents: number) =>
  (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });

export const totals = (grants: Grant[]) =>
  HOPS.map((h) => ({ ...h, cents: grants.reduce((sum, g) => sum + g[h.key], 0) }));

export const differs = (g: Grant, hop: number) => hop > 0 && g[HOPS[hop].key] !== g[HOPS[hop - 1].key];
