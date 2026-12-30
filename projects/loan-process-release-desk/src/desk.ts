import { complete, node, type Process } from "./bpmn.js";
import { candidate, check, type Change } from "./release.js";

export const ROLES = ["applicant", "officer", "underwriter", "engineer"] as const;
export type Role = (typeof ROLES)[number];
export interface App {
  id: string; borrower: string; amount: number; purpose: string; income: number; taxIdLast4: string;
  creditScore: number; notes: string; at: string; passed: string[]; vars: Record<string, number>;
}

const SEED: [string, string, number, string, number, number, string][] = [
  ["LN-1001", "Ada Example", 312000, "Home purchase", 118000, 711, "manualVerify"],
  ["LN-1002", "Ben Sample", 455000, "Home purchase", 164000, 742, "underwrite"],
  ["LN-1003", "Cy Placeholder", 88000, "Equipment", 72000, 668, "collectDocuments"],
  ["LN-1004", "Dee Fictive", 640000, "Commercial property", 290000, 689, "secondApproval"],
  ["LN-1005", "Eli Mockford", 265000, "Refinance", 101000, 704, "manualVerify"],
  ["LN-1006", "Fay Testerton", 385000, "Home purchase", 133000, 758, "underwrite"],
  ["LN-1007", "Gus Dummy", 42000, "Vehicle", 58000, 590, "collectDocuments"],
  ["LN-1008", "Hal Invented", 298000, "Refinance", 97000, 637, "manualVerify"],
];
const PASSED: Record<string, string[]> = {
  collectDocuments: ["start"],
  manualVerify: ["start", "collectDocuments", "creditCheck"],
  underwrite: ["start", "collectDocuments", "creditCheck", "manualVerify"],
  secondApproval: ["start", "collectDocuments", "creditCheck", "manualVerify", "underwrite"],
};

export class Desk {
  apps: App[];
  log: string[] = [];
  constructor(public process: Process) {
    this.apps = SEED.map(([id, borrower, amount, purpose, income, creditScore, at], i) => ({
      id, borrower, amount, purpose, income, creditScore, at, taxIdLast4: String(1200 + i * 731).slice(-4),
      notes: creditScore < 700 ? "Ask for 24 months of statements." : "Nothing unusual.",
      passed: [...PASSED[at]!], vars: { amount, creditScore },
    }));
  }

  visible(role: Role): App[] {
    return role === "applicant" ? this.apps.filter((a) => a.id === "LN-1001" || a.id === "LN-1007") : this.apps;
  }

  act(role: Role, id: string, approve: boolean): App {
    const a = this.visible(role).find((x) => x.id === id);
    if (!a) throw new Error(`${id} is not one of yours`);
    const task = node(this.process, a.at);
    if (task?.kind !== "userTask") throw new Error(`${id} is already closed`);
    if (task.group !== role) throw new Error(`"${task.name}" belongs to the ${task.group}, not the ${role}`);
    if (!approve) {
      if (role === "applicant") throw new Error("only staff can decline");
      a.passed.push(a.at);
      a.at = "declined";
    } else {
      const r = complete(this.process, a.at, a.vars);
      a.passed.push(...r.passed);
      a.at = r.at;
    }
    this.log.push(`${role} ${approve ? "completed" : "declined at"} "${task.name}" on ${id}`);
    return a;
  }

  preview(change: Change, mapTo?: string) {
    const cand = candidate(this.process, change);
    const rows = check(this.process, cand, this.apps, mapTo);
    const stranded = rows.filter((r) => r.effect === "STRANDED").length;
    const missed = rows.filter((r) => r.effect === "MISSES_NEW_CHECK").length;
    return {
      version: cand.version, rows, canRelease: stranded === 0,
      verdict: stranded ? `BLOCKED: ${stranded} waiting application(s) would be stranded`
        : missed ? `Can release, but ${missed} application(s) would skip the new check` : "Can release: no application is stranded",
      newTasks: cand.nodes.filter((n) => n.kind !== "exclusiveGateway" && !node(this.process, n.id)).map((n) => ({ id: n.id, name: n.name })),
      cand,
    };
  }

  release(role: Role, change: Change, mapTo?: string): number {
    if (role !== "engineer") throw new Error(`only the engineer can release, not the ${role}`);
    const r = this.preview(change, mapTo);
    if (!r.canRelease) throw new Error(r.verdict);
    for (const a of this.apps) {
      if (node(this.process, a.at)?.kind === "userTask" && !node(r.cand, a.at)) {
        a.at = mapTo!;
        if (node(r.cand, a.at)!.kind === "serviceTask") {
          const done = complete(r.cand, a.at, a.vars);
          a.passed.push(...done.passed);
          a.at = done.at;
        }
      }
    }
    this.process = r.cand;
    this.log.push(`engineer released version ${r.version}`);
    return r.version;
  }
}
