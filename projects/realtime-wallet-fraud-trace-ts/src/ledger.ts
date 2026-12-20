import { createHash } from "node:crypto";

export type Kind = "deposit" | "play" | "redeem" | "chargeback";

export interface Line {
  account: string;
  amount: number;
}

export interface Entry {
  seq: number;
  id: string;
  ts: number;
  kind: Kind;
  player: string;
  device: string;
  idem: string;
  lines: Line[];
  prev: string;
  hash: string;
}

export interface Command {
  kind: Kind;
  player: string;
  device: string;
  idem: string;
  ts: number;
  amount: number;
  win?: number;
}

export type Posted =
  | { ok: true; entry: Entry; replay: boolean }
  | { ok: false; reason: "insufficient_funds" | "bad_amount" };

export const GENESIS = "0".repeat(64);

const PAYMENTS = "payments";
const HOUSE = "house";
export const walletOf = (p: string) => `wallet:${p}`;

function digest(e: Omit<Entry, "hash">): string {
  const body = JSON.stringify([e.seq, e.id, e.ts, e.kind, e.player, e.device, e.idem, e.lines, e.prev]);
  return createHash("sha256").update(body).digest("hex");
}

export class Ledger {
  readonly entries: Entry[] = [];
  private balances = new Map<string, number>();
  private byIdem = new Map<string, Entry>();

  balance(account: string): number {
    return this.balances.get(account) ?? 0;
  }

  head(): string {
    return this.entries.at(-1)?.hash ?? GENESIS;
  }

  post(c: Command): Posted {
    const seen = this.byIdem.get(c.idem);
    if (seen) return { ok: true, entry: seen, replay: true };
    if (!Number.isInteger(c.amount) || c.amount <= 0) return { ok: false, reason: "bad_amount" };
    const w = walletOf(c.player);
    let lines: Line[];
    switch (c.kind) {
      case "deposit":
        lines = [{ account: PAYMENTS, amount: -c.amount }, { account: w, amount: c.amount }];
        break;
      case "play": {
        if (this.balance(w) < c.amount) return { ok: false, reason: "insufficient_funds" };
        const win = c.win ?? 0;
        lines = [{ account: w, amount: -c.amount }, { account: HOUSE, amount: c.amount }];
        if (win > 0) lines.push({ account: HOUSE, amount: -win }, { account: w, amount: win });
        break;
      }
      case "redeem":
        if (this.balance(w) < c.amount) return { ok: false, reason: "insufficient_funds" };
        lines = [{ account: w, amount: -c.amount }, { account: PAYMENTS, amount: c.amount }];
        break;
      case "chargeback":
        lines = [{ account: w, amount: -c.amount }, { account: PAYMENTS, amount: c.amount }];
        break;
    }
    const seq = this.entries.length;
    const base = { seq, id: `tx-${String(seq).padStart(6, "0")}`, ts: c.ts, kind: c.kind, player: c.player, device: c.device, idem: c.idem, lines, prev: this.head() };
    const entry: Entry = { ...base, hash: digest(base) };
    this.entries.push(entry);
    this.byIdem.set(c.idem, entry);
    for (const l of lines) this.balances.set(l.account, this.balance(l.account) + l.amount);
    return { ok: true, entry, replay: false };
  }

  verify(): { ok: true; entries: number } | { ok: false; entries: number; brokenAt: number; why: string } {
    let prev = GENESIS;
    for (const e of this.entries) {
      if (e.prev !== prev) return { ok: false, entries: this.entries.length, brokenAt: e.seq, why: "chain link does not match the previous entry" };
      if (e.lines.reduce((s, l) => s + l.amount, 0) !== 0) return { ok: false, entries: this.entries.length, brokenAt: e.seq, why: "debits and credits do not net to zero" };
      const { hash, ...rest } = e;
      if (digest(rest) !== hash) return { ok: false, entries: this.entries.length, brokenAt: e.seq, why: "entry content does not match its hash" };
      prev = hash;
    }
    return { ok: true, entries: this.entries.length };
  }

  trace(player: string): Entry[] {
    return this.entries.filter((e) => e.player === player);
  }
}
