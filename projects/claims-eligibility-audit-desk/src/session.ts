import { DatabaseSync } from "node:sqlite";
import { append } from "./audit";
import { openDb } from "./db";
import { Migration } from "./migration";
import { ALERT_REVEALS, Role } from "./policy";

export interface Alert { id: string; rule: string; actor: string; at: string; runbook: string[] }

export const RUNBOOK = {
  "bulk-reveal": [
    "Open the audit trail and filter on the actor in this alert.",
    "Read each stated reason. Treatment, payment or operations reasons tied to a claim are fine.",
    "If the reasons are vague or repeated, suspend the reveal permission for the actor and tell the privacy officer the same day.",
    "Record the outcome as a new audit entry. Do not edit or delete anything.",
  ],
};

export class Session {
  db: DatabaseSync = openDb();
  migration = new Migration(this.db);
  alerts: Alert[] = [];
  touched = Date.now();
  reveals = new Map<string, number[]>();

  constructor(public clock: () => number = Date.now) {}

  audit(actor: string, role: Role | string, action: string, target: string, detail: string): void {
    append(this.db, this.clock(), actor, role, action, target, detail);
  }

  noteReveal(actor: string): void {
    const now = this.clock();
    const recent = (this.reveals.get(actor) ?? []).filter((t) => now - t < 10 * 60_000);
    recent.push(now);
    this.reveals.set(actor, recent);
    if (recent.length >= ALERT_REVEALS && !this.alerts.some((a) => a.actor === actor)) {
      this.alerts.push({ id: `A${this.alerts.length + 1}`, rule: `${ALERT_REVEALS} PHI reveals by one user in 10 minutes`, actor, at: new Date(now).toISOString(), runbook: RUNBOOK["bulk-reveal"] });
      this.audit("system", "system", "alert.raised", actor, `bulk-reveal`);
    }
  }

  close(): void {
    this.db.close();
  }
}
