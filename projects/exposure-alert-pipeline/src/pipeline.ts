import { createHash } from "node:crypto";
import type { DatabaseSync } from "node:sqlite";
import { classify, KINDS, type Kind, type Signal } from "./classify.ts";
import { fingerprint, maskAddress, maskEmail, maskPhone, scrub } from "./redact.ts";

export const MAX_ATTEMPTS = 4;
export const BACKOFF_MS = (attempt: number): number => 1000 * 2 ** (attempt - 1);

export interface Incoming {
  memberId: string;
  kind: Kind;
  value: string;
  source: string;
  familyMember?: boolean;
  financialAccount?: boolean;
}

export type Clock = () => number;

export class ValidationError extends Error {}
export class IdempotencyConflict extends Error {}

export function validate(b: unknown): Incoming {
  const x = b as Partial<Incoming> | null;
  if (!x || typeof x !== "object") throw new ValidationError("body must be an object");
  if (!x.memberId || !/^[a-z0-9-]{2,40}$/.test(x.memberId)) throw new ValidationError("memberId must be 2-40 chars of a-z, 0-9, -");
  if (!x.kind || !KINDS.includes(x.kind)) throw new ValidationError(`kind must be one of ${KINDS.join(", ")}`);
  if (typeof x.value !== "string" || x.value.length < 3 || x.value.length > 200) throw new ValidationError("value must be 3-200 chars");
  if (typeof x.source !== "string" || !x.source) throw new ValidationError("source is required");
  return { memberId: x.memberId, kind: x.kind, value: x.value, source: x.source, familyMember: !!x.familyMember, financialAccount: !!x.financialAccount };
}

function maskFor(kind: Kind, v: string): string {
  if (v.includes("@")) return maskEmail(v);
  if (kind === "exposed_home_address") return maskAddress(v);
  if (/^[+\d][\d\s().-]{7,}$/.test(v)) return maskPhone(v);
  return scrub(v);
}

export interface Notifier {
  failuresRemaining: number;
  sent: { caseId: number; route: string }[];
  send(caseId: number, route: string): void;
}

export function makeNotifier(): Notifier {
  const n: Notifier = {
    failuresRemaining: 0,
    sent: [],
    send(caseId, route) {
      if (n.failuresRemaining > 0) {
        n.failuresRemaining--;
        throw new Error("notification provider unavailable (503)");
      }
      n.sent.push({ caseId, route });
    },
  };
  return n;
}

export class Pipeline {
  readonly db: DatabaseSync;
  readonly clock: Clock;
  readonly notifier: Notifier;

  constructor(db: DatabaseSync, clock: Clock, notifier: Notifier) {
    this.db = db;
    this.clock = clock;
    this.notifier = notifier;
  }

  ingest(key: string, raw: unknown): { id: number; replay: boolean } {
    const inc = validate(raw);
    const bodyHash = createHash("sha256").update(JSON.stringify(inc)).digest("hex");
    const existing = this.db.prepare("SELECT id, body_hash FROM events WHERE idem_key = ?").get(key) as { id: number; body_hash: string } | undefined;
    if (existing) {
      if (existing.body_hash !== bodyHash) throw new IdempotencyConflict("Idempotency-Key was already used with a different body");
      return { id: existing.id, replay: true };
    }
    const now = this.clock();
    const r = this.db
      .prepare(
        `INSERT INTO events (idem_key, body_hash, member_id, kind, masked_value, fingerprint, source, flags, status, next_at, created_at)
         VALUES (?,?,?,?,?,?,?,?, 'queued', ?, ?)`,
      )
      .run(key, bodyHash, inc.memberId, inc.kind, maskFor(inc.kind, inc.value), fingerprint(inc.value), inc.source,
        JSON.stringify({ familyMember: inc.familyMember, financialAccount: inc.financialAccount }), now, now);
    return { id: Number(r.lastInsertRowid), replay: false };
  }

  tick(): { processed: number; done: number; retried: number; dead: number } {
    const now = this.clock();
    const due = this.db.prepare("SELECT * FROM events WHERE status IN ('queued','retry') AND next_at <= ? ORDER BY id").all(now) as unknown as EventRow[];
    const out = { processed: 0, done: 0, retried: 0, dead: 0 };
    for (const ev of due) {
      out.processed++;
      try {
        this.handle(ev, now);
        this.db.prepare("UPDATE events SET status='done', attempts=attempts+1, last_error=NULL WHERE id=?").run(ev.id);
        out.done++;
      } catch (e) {
        const attempts = ev.attempts + 1;
        const msg = scrub(e instanceof Error ? e.message : String(e));
        if (attempts >= MAX_ATTEMPTS) {
          this.db.prepare("UPDATE events SET status='dead', attempts=?, last_error=? WHERE id=?").run(attempts, msg, ev.id);
          out.dead++;
        } else {
          this.db.prepare("UPDATE events SET status='retry', attempts=?, last_error=?, next_at=? WHERE id=?").run(attempts, msg, now + BACKOFF_MS(attempts), ev.id);
          out.retried++;
        }
      }
    }
    return out;
  }

  private handle(ev: EventRow, now: number): void {
    const flags = JSON.parse(ev.flags) as { familyMember: boolean; financialAccount: boolean };
    const prior = this.db.prepare("SELECT id, sightings, created_at FROM cases WHERE member_id=? AND kind=? AND fingerprint=?")
      .get(ev.member_id, ev.kind, ev.fingerprint) as { id: number; sightings: number; created_at: number } | undefined;
    const signal: Signal = { kind: ev.kind as Kind, value: ev.masked_value, source: ev.source, ...flags };
    const v = classify(signal, prior ? prior.sightings : 0);
    this.db.exec("BEGIN");
    try {
      let caseId: number;
      if (prior) {
        caseId = prior.id;
        this.db.prepare("UPDATE cases SET sightings=sightings+1, score=?, severity=?, route=?, reasons=? WHERE id=?")
          .run(v.score, v.severity, v.route, JSON.stringify(v.reasons), prior.id);
      } else {
        const r = this.db.prepare(
          `INSERT INTO cases (member_id, kind, fingerprint, masked_value, score, severity, route, reasons, created_at) VALUES (?,?,?,?,?,?,?,?,?)`,
        ).run(ev.member_id, ev.kind, ev.fingerprint, ev.masked_value, v.score, v.severity, v.route, JSON.stringify(v.reasons), now);
        caseId = Number(r.lastInsertRowid);
      }
      this.notifier.send(caseId, v.route);
      this.db.prepare("INSERT INTO audit (at, actor, action, subject) VALUES (?,?,?,?)").run(now, "pipeline", `case.${prior ? "merged" : "opened"}`, `case:${caseId}`);
      this.db.exec("COMMIT");
    } catch (e) {
      this.db.exec("ROLLBACK");
      throw e;
    }
  }

  replay(id: number, actor: string): boolean {
    const r = this.db.prepare("UPDATE events SET status='queued', attempts=0, next_at=?, last_error=NULL WHERE id=? AND status='dead'").run(this.clock(), id);
    if (Number(r.changes) === 1) {
      this.db.prepare("INSERT INTO audit (at, actor, action, subject) VALUES (?,?,?,?)").run(this.clock(), actor, "dlq.replay", `event:${id}`);
      return true;
    }
    return false;
  }

  events(): EventRow[] {
    return this.db.prepare("SELECT id, idem_key, member_id, kind, masked_value, status, attempts, next_at, last_error FROM events ORDER BY id DESC LIMIT 100").all() as unknown as EventRow[];
  }

  cases(memberId?: string): unknown[] {
    const rows = memberId
      ? this.db.prepare("SELECT * FROM cases WHERE member_id=? ORDER BY score DESC, id").all(memberId)
      : this.db.prepare("SELECT * FROM cases ORDER BY score DESC, id").all();
    return (rows as Record<string, unknown>[]).map((r) => ({ ...r, reasons: JSON.parse(String(r.reasons)) }));
  }

  metrics(): Record<string, number> {
    const rows = this.db.prepare("SELECT status, COUNT(*) AS n FROM events GROUP BY status").all() as { status: string; n: number }[];
    const m: Record<string, number> = { queued: 0, retry: 0, done: 0, dead: 0 };
    for (const r of rows) m[r.status] = r.n;
    m.cases = (this.db.prepare("SELECT COUNT(*) AS n FROM cases").get() as { n: number }).n;
    m.notified = this.notifier.sent.length;
    return m;
  }

  audit(): unknown[] {
    return this.db.prepare("SELECT at, actor, action, subject FROM audit ORDER BY id DESC LIMIT 50").all();
  }
}

export interface EventRow {
  id: number;
  idem_key: string;
  member_id: string;
  kind: string;
  masked_value: string;
  fingerprint: string;
  source: string;
  flags: string;
  status: string;
  attempts: number;
  next_at: number;
  last_error: string | null;
}
