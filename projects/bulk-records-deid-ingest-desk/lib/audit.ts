import { createHash } from "node:crypto";

export type AuditEntry = { seq: number; at: string; actor: string; action: string; detail: string; prev: string; hash: string };

const h = (s: string) => createHash("sha256").update(s).digest("hex");
const entryHash = (e: Omit<AuditEntry, "hash">) => h(`${e.seq}|${e.at}|${e.actor}|${e.action}|${e.detail}|${e.prev}`);

export class AuditLog {
  entries: AuditEntry[] = [];
  add(actor: string, action: string, detail: string, at = new Date().toISOString()): AuditEntry {
    const prev = this.entries.at(-1)?.hash ?? "genesis";
    const base = { seq: this.entries.length + 1, at, actor, action, detail, prev };
    const e = { ...base, hash: entryHash(base) };
    this.entries.push(e);
    return e;
  }
  verify() {
    return verifyEntries(this.entries);
  }
}

export function verifyEntries(entries: AuditEntry[]): { ok: boolean; brokenAt: number | null } {
  let prev = "genesis";
  for (const e of entries) {
    if (e.prev !== prev || entryHash(e) !== e.hash) return { ok: false, brokenAt: e.seq };
    prev = e.hash;
  }
  return { ok: true, brokenAt: null };
}
