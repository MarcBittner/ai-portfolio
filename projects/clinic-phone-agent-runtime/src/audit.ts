import { sha256 } from "./util.ts";

export interface AuditEntry {
  seq: number;
  at: string;
  actor: string;
  action: string;
  subject: string;
  phi: string[];
  detail: string;
  prev: string;
  hash: string;
}

export interface Verify {
  ok: boolean;
  checked: number;
  brokenAt?: number;
  reason?: string;
}

const GENESIS = "0".repeat(64);

function digest(e: Omit<AuditEntry, "hash">): string {
  return sha256(e.prev + JSON.stringify([e.seq, e.at, e.actor, e.action, e.subject, e.phi, e.detail]));
}

export class AuditLog {
  entries: AuditEntry[] = [];

  append(actor: string, action: string, subject: string, phi: string[], detail: string): AuditEntry {
    const prev = this.entries.length ? this.entries[this.entries.length - 1].hash : GENESIS;
    const base = { seq: this.entries.length + 1, at: new Date().toISOString(), actor, action, subject, phi, detail, prev };
    const e: AuditEntry = { ...base, hash: digest(base) };
    this.entries.push(e);
    if (this.entries.length > 2000) this.entries.splice(0, 500);
    return e;
  }

  verify(): Verify {
    let prev = this.entries.length ? this.entries[0].prev : GENESIS;
    for (const e of this.entries) {
      if (e.prev !== prev) return { ok: false, checked: e.seq, brokenAt: e.seq, reason: "previous-hash link does not match" };
      const { hash, ...rest } = e;
      if (digest(rest) !== hash) return { ok: false, checked: e.seq, brokenAt: e.seq, reason: "entry content does not match its hash" };
      prev = hash;
    }
    return { ok: true, checked: this.entries.length };
  }

  tamper(seq: number): AuditEntry | undefined {
    const e = this.entries.find((x) => x.seq === seq);
    if (!e) return undefined;
    e.detail = e.detail + " [edited after the fact]";
    return e;
  }
}
