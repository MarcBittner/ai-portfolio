export type Platform = "ios" | "android" | "web";
export type Decision = "promote" | "hold" | "halt" | "done";
export type Owner = "Client platform team" | "Product team";
export type FlowName = "Join live stream" | "Place bid" | "Checkout";

export interface Flow {
  name: FlowName;
  success: number;
  baseline: number;
  p95Ms: number;
  p95BudgetMs: number;
}

export interface Release {
  platform: Platform;
  version: string;
  stage: number;
  sessions: number;
  crashFree: number;
  flows: Flow[];
  checks: { name: string; status: "passed" | "failed" | "skipped" }[];
  staleDependencies: { name: string; behind: string; security: boolean }[];
  rollbackReady: boolean;
}

export interface Finding {
  level: "halt" | "hold" | "note";
  signal: string;
  detail: string;
  owner: Owner;
}

export const STAGES = [1, 10, 25, 50, 100] as const;
export const MIN_SESSIONS = 2000;
export const CRASH_FREE_FLOOR = 99.5;
export const FLOW_DROP_HALT = 1.0;
export const FLOW_DROP_HOLD = 0.3;

export const PLATFORM_LABEL: Record<Platform, string> = { ios: "iOS", android: "Android", web: "Web" };

const pct = (n: number) => `${n.toFixed(2)}%`;

export function evaluate(r: Release): { decision: Decision; findings: Finding[] } {
  const findings: Finding[] = [];
  const add = (level: Finding["level"], signal: string, detail: string, owner: Owner) =>
    findings.push({ level, signal, detail, owner });

  if (r.crashFree < CRASH_FREE_FLOOR) {
    add("halt", "Crash-free sessions", `${pct(r.crashFree)} is under the ${pct(CRASH_FREE_FLOOR)} floor`, "Client platform team");
  }
  for (const f of r.flows) {
    const drop = f.baseline - f.success;
    if (drop >= FLOW_DROP_HOLD) {
      add(
        drop >= FLOW_DROP_HALT ? "halt" : "hold",
        f.name,
        `success ${pct(f.success)}, ${drop.toFixed(2)} points under the last release`,
        "Product team",
      );
    }
    if (f.p95Ms > f.p95BudgetMs) {
      add("hold", f.name, `p95 ${f.p95Ms} ms is over the ${f.p95BudgetMs} ms budget`, "Product team");
    }
  }
  for (const c of r.checks) {
    if (c.status !== "passed") add("hold", "PR validation", `required check "${c.name}" ${c.status}`, "Client platform team");
  }
  for (const d of r.staleDependencies) {
    add(d.security ? "hold" : "note", "Dependency health", `${d.name} is ${d.behind} behind${d.security ? ", security fix pending" : ""}`, "Client platform team");
  }
  if (!r.rollbackReady) add("hold", "Rollback", "no tested kill switch or rollback for this release", "Client platform team");
  if (r.sessions < MIN_SESSIONS) {
    add("hold", "Sample size", `${r.sessions} of ${MIN_SESSIONS} sessions needed at this stage`, "Client platform team");
  }

  const decision: Decision = findings.some((f) => f.level === "halt")
    ? "halt"
    : findings.some((f) => f.level === "hold")
      ? "hold"
      : r.stage === 100
        ? "done"
        : "promote";
  return { decision, findings };
}

export function nextStage(stage: number): number {
  return STAGES.find((s) => s > stage) ?? 100;
}

export function promote(r: Release): Release {
  return evaluate(r).decision === "promote" ? { ...r, stage: nextStage(r.stage), sessions: 0 } : r;
}
