export type Check = {
  code: string;
  effect: string;
  passed: boolean;
  detail: string;
};

export type Outcome = "pass" | "quarantine" | "reject" | "";

export function outcomeLabel(outcome: string): string {
  switch (outcome) {
    case "pass":
      return "pass";
    case "quarantine":
      return "quarantine";
    case "reject":
      return "reject";
    default:
      return "unscreened";
  }
}

export function outcomeTone(outcome: string): "ok" | "warn" | "bad" | "muted" {
  switch (outcome) {
    case "pass":
    case "approved":
    case "accepted":
    case "screened":
      return "ok";
    case "quarantine":
    case "pending":
    case "intake":
      return "warn";
    case "reject":
    case "rejected":
      return "bad";
    default:
      return "muted";
  }
}

export function formatDays(days: number | null | undefined): string {
  if (days === null || days === undefined || Number.isNaN(days)) return "no stock";
  if (days < 0) return `expired ${-days} day${-days === 1 ? "" : "s"} ago`;
  if (days === 0) return "expires today";
  return `in ${days} day${days === 1 ? "" : "s"}`;
}

export function failedChecks(checks: Check[]): Check[] {
  return checks.filter((c) => !c.passed);
}

export function routeLabel(donorState: string, destinationState: string): string {
  return donorState === destinationState ? "intrastate" : "interstate";
}

export function bucketLabel(key: string): string {
  switch (key) {
    case "expired":
      return "Expired";
    case "0_30":
      return "0-30 days";
    case "31_90":
      return "31-90 days";
    case "91_180":
      return "91-180 days";
    case "181_plus":
      return "181+ days";
    default:
      return "No active stock";
  }
}
