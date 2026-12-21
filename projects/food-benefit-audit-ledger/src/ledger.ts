import { createHash } from "node:crypto";

export type AuthStatus = "requested" | "approved" | "denied" | "fulfilling" | "fulfilled";

export interface LedgerEvent {
  seq: number;
  authId: string;
  type: "requested" | "approved" | "denied" | "order_placed" | "delivered" | "closed";
  actor: string;
  data: Record<string, string | number>;
  at: string;
  prevHash: string;
  hash: string;
}

const GENESIS = "0".repeat(64);

export function hashEvent(e: Omit<LedgerEvent, "hash">): string {
  const body = JSON.stringify([e.seq, e.authId, e.type, e.actor, e.data, e.at, e.prevHash]);
  return createHash("sha256").update(body).digest("hex");
}

export class Ledger {
  readonly events: LedgerEvent[] = [];

  append(authId: string, type: LedgerEvent["type"], actor: string, data: LedgerEvent["data"], at = new Date().toISOString()): LedgerEvent {
    const prevHash = this.events.at(-1)?.hash ?? GENESIS;
    const partial = { seq: this.events.length + 1, authId, type, actor, data, at, prevHash };
    const e = { ...partial, hash: hashEvent(partial) };
    this.events.push(e);
    return e;
  }

  forAuth(authId: string): LedgerEvent[] {
    return this.events.filter((e) => e.authId === authId);
  }

  verify(): { ok: boolean; checked: number; brokenAtSeq?: number; reason?: string } {
    let prev = GENESIS;
    for (const e of this.events) {
      if (e.prevHash !== prev) return { ok: false, checked: e.seq - 1, brokenAtSeq: e.seq, reason: "previous hash does not match" };
      const { hash, ...rest } = e;
      if (hashEvent(rest) !== hash) return { ok: false, checked: e.seq - 1, brokenAtSeq: e.seq, reason: "event content does not match its hash" };
      prev = hash;
    }
    return { ok: true, checked: this.events.length };
  }
}
