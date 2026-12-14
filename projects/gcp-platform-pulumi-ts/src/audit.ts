import { createHash } from "node:crypto";
import type { Gate } from "./gates.js";

export const MAX_SESSIONS = 200;
export class ChangeError extends Error {}

export interface Change { id: string; service: string; status: "blocked" | "proposed" | "approved" | "applied"; blocked_by: string[] }
export interface Entry { seq: number; actor: string; action: string; target: string; prev: string; hash: string }

export class Session {
  change: Change | null = null;
  log: Entry[] = [];
  private count = 0;

  record(actor: string, action: string, target: string) {
    const prev = this.log.at(-1)?.hash ?? "0".repeat(64);
    const entry = { seq: this.log.length + 1, actor, action, target, prev };
    this.log.push({ ...entry, hash: createHash("sha256").update(JSON.stringify(entry)).digest("hex") });
  }

  propose(service: string, gates: Gate[]): Change {
    this.count++;
    const blocked = gates.filter((g) => !g.ok).map((g) => g.id);
    this.change = { id: `CHG-${this.count}`, service, status: blocked.length ? "blocked" : "proposed", blocked_by: blocked };
    this.record("planner", this.change.status === "blocked" ? "blocked" : "proposed", `${this.change.id} ${service}`);
    return this.change;
  }

  private current(id: string): Change {
    if (!this.change || this.change.id !== id) throw new ChangeError("unknown change; plan the request again");
    return this.change;
  }

  approve(id: string, approver: string): Change {
    const c = this.current(id);
    if (c.status !== "proposed") throw new ChangeError(`cannot approve a ${c.status} change`);
    c.status = "approved";
    this.record(approver, "approved", id);
    return c;
  }

  apply(id: string): Change {
    const c = this.current(id);
    if (c.status !== "approved") throw new ChangeError(`apply refused: change is ${c.status}, not approved`);
    c.status = "applied";
    this.record("pulumi up (simulated)", "applied", id);
    return c;
  }
}

export function verifyChain(log: Entry[]): boolean {
  let prev = "0".repeat(64);
  return log.every((e) => {
    const { hash, ...rest } = e;
    const ok = e.prev === prev && createHash("sha256").update(JSON.stringify(rest)).digest("hex") === hash;
    prev = hash;
    return ok;
  });
}

export class Store {
  private items = new Map<string, Session>();
  get(key: string): Session {
    const s = this.items.get(key) ?? new Session();
    this.items.delete(key);
    this.items.set(key, s);
    while (this.items.size > MAX_SESSIONS) this.items.delete(this.items.keys().next().value as string);
    return s;
  }
}
