import { MIN_SESSIONS, type Release } from "./gate.js";

export interface Fix {
  id: string;
  label: string;
  result: string;
  apply: (r: Release) => Release;
}

const baseline = (name: string) => (r: Release): Release => ({
  ...r,
  flows: r.flows.map((f) => (f.name === name ? { ...f, success: f.baseline, p95Ms: Math.round(f.p95BudgetMs * 0.6) } : f)),
});

export function fixesFor(r: Release): Fix[] {
  const fixes: Fix[] = [];
  if (r.platform === "android" && r.flows.some((f) => f.name === "Place bid" && f.success < f.baseline - 0.3)) {
    fixes.push({
      id: "flag",
      label: "Turn off the new bid sheet flag",
      result: "New bid sheet turned off by remote flag. Bidding and crash rate are back to the last release.",
      apply: (x) => ({ ...baseline("Place bid")(x), crashFree: 99.84 }),
    });
  }
  if (r.checks.some((c) => c.status !== "passed")) {
    fixes.push({
      id: "check",
      label: "Run the skipped bid flow test",
      result: "Bid flow UI test ran on the release build and passed.",
      apply: (x) => ({ ...x, checks: x.checks.map((c) => ({ ...c, status: "passed" })) }),
    });
  }
  if (r.staleDependencies.some((d) => d.security)) {
    fixes.push({
      id: "deps",
      label: "Ship the payment form patch",
      result: "Payment form library patched. Checkout success and speed are back to the last release.",
      apply: (x) => ({ ...baseline("Checkout")(x), staleDependencies: x.staleDependencies.filter((d) => !d.security) }),
    });
  }
  if (r.sessions < MIN_SESSIONS) {
    fixes.push({
      id: "traffic",
      label: "Add one hour of traffic",
      result: "One hour of sample traffic arrived at this stage.",
      apply: (x) => ({ ...x, sessions: x.sessions + 4200 }),
    });
  }
  return fixes;
}
