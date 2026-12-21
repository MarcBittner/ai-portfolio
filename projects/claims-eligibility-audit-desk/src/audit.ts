import { createHash } from "node:crypto";
import { DatabaseSync } from "node:sqlite";

export interface AuditRow { seq: number; ts: string; actor: string; role: string; action: string; target: string; detail: string; prev_hash: string; hash: string }

const GENESIS = "0".repeat(64);
const digest = (prev: string, r: Omit<AuditRow, "seq" | "hash" | "prev_hash">) =>
  createHash("sha256").update(prev + JSON.stringify([r.ts, r.actor, r.role, r.action, r.target, r.detail])).digest("hex");

export function append(db: DatabaseSync, now: number, actor: string, role: string, action: string, target: string, detail: string): void {
  const last = db.prepare("SELECT hash FROM audit ORDER BY seq DESC LIMIT 1").get() as { hash: string } | undefined;
  const prev = last?.hash ?? GENESIS;
  const ts = new Date(now).toISOString();
  const hash = digest(prev, { ts, actor, role, action, target, detail });
  db.prepare("INSERT INTO audit (ts,actor,role,action,target,detail,prev_hash,hash) VALUES (?,?,?,?,?,?,?,?)").run(ts, actor, role, action, target, detail, prev, hash);
}

export function list(db: DatabaseSync): AuditRow[] {
  return db.prepare("SELECT * FROM audit ORDER BY seq").all() as unknown as AuditRow[];
}

export function verify(rows: AuditRow[]): { ok: boolean; brokenAt?: number } {
  let prev = GENESIS;
  for (const r of rows) {
    if (r.prev_hash !== prev || r.hash !== digest(prev, r)) return { ok: false, brokenAt: r.seq };
    prev = r.hash;
  }
  return { ok: true };
}
