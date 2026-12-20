import { Ledger } from "./ledger.ts";
import type { Command, Entry, Kind, Posted } from "./ledger.ts";
import { FraudRules } from "./rules.ts";
import type { Alert } from "./rules.ts";

export type Scenario = "bot-burst" | "cashout-wash" | "device-ring" | "chargeback" | "double-submit";
export const SCENARIOS: readonly Scenario[] = ["bot-burst", "cashout-wash", "device-ring", "chargeback", "double-submit"];

const T0 = Date.parse("2026-12-01T12:00:00Z");

function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export interface Rejected { kind: Kind; player: string; reason: string }

export class Sandbox {
  ledger = new Ledger();
  rules = new FraudRules();
  version = 0;
  rejected: Rejected[] = [];
  replays = 0;
  private clock = T0;
  private rand = rng(7);
  private nextId = 0;
  private lastBurst: { events: number; ms: number; perSecond: number; p99Micros: number } | null = null;

  now(): number {
    return this.clock;
  }

  advance(ms: number): void {
    this.clock += ms;
  }

  submit(c: Omit<Command, "ts" | "idem"> & { ts?: number; idem?: string }): Posted {
    const cmd: Command = { ...c, ts: c.ts ?? this.clock, idem: c.idem ?? `auto-${this.nextId++}` };
    const r = this.ledger.post(cmd);
    if (!r.ok) this.rejected.push({ kind: cmd.kind, player: cmd.player, reason: r.reason });
    else if (r.replay) this.replays += 1;
    else this.rules.observe(r.entry, cmd.amount);
    this.version += 1;
    return r;
  }

  traffic(n: number): { events: number; ms: number; perSecond: number; p99Micros: number } {
    const lat: number[] = [];
    const before = this.ledger.entries.length;
    const start = process.hrtime.bigint();
    for (let i = 0; i < n; i++) {
      const p = `p${String(Math.floor(this.rand() * 400)).padStart(3, "0")}`;
      const t0 = process.hrtime.bigint();
      this.advance(2 + Math.floor(this.rand() * 40));
      const dev = `dev-${p}`;
      if (this.ledger.balance(`wallet:${p}`) < 20) this.submit({ kind: "deposit", player: p, device: dev, amount: 100 + Math.floor(this.rand() * 400) });
      const stake = 1 + Math.floor(this.rand() * 10);
      const win = this.rand() < 0.45 ? Math.floor(stake * (0.5 + this.rand() * 1.4)) : 0;
      this.submit({ kind: "play", player: p, device: dev, amount: stake, win });
      lat.push(Number(process.hrtime.bigint() - t0) / 1000);
    }
    const ms = Number(process.hrtime.bigint() - start) / 1e6;
    lat.sort((a, b) => a - b);
    this.lastBurst = { events: this.ledger.entries.length - before, ms: Math.round(ms * 10) / 10, perSecond: Math.round((this.ledger.entries.length - before) / (ms / 1000)), p99Micros: Math.round(lat[Math.floor(lat.length * 0.99)] ?? 0) };
    return this.lastBurst;
  }

  run(s: Scenario): { alerts: Alert[]; note: string } {
    const before = this.rules.alerts.length;
    const tag = this.nextId;
    let note = "";
    const dep = (player: string, device: string, amount: number) => this.submit({ kind: "deposit", player, device, amount });
    switch (s) {
      case "bot-burst": {
        const p = `bot-${tag}`;
        dep(p, `dev-${p}`, 5000);
        for (let i = 0; i < 60; i++) {
          this.advance(5);
          this.submit({ kind: "play", player: p, device: `dev-${p}`, amount: 5, win: i % 3 === 0 ? 6 : 0 });
        }
        note = "60 plays from one account in 300 ms";
        break;
      }
      case "cashout-wash": {
        const p = `wash-${tag}`;
        dep(p, `dev-${p}`, 2000);
        this.advance(30_000);
        this.submit({ kind: "play", player: p, device: `dev-${p}`, amount: 50, win: 0 });
        this.advance(30_000);
        this.submit({ kind: "redeem", player: p, device: `dev-${p}`, amount: 1900 });
        note = "deposited 2000, staked 50, redeemed 1900 within two minutes";
        break;
      }
      case "device-ring": {
        const dev = `dev-ring-${tag}`;
        for (let i = 0; i < 4; i++) {
          const p = `ring-${tag}-${i}`;
          dep(p, dev, 500);
          this.advance(1000);
          this.submit({ kind: "play", player: p, device: dev, amount: 10, win: 12 });
          this.advance(1000);
          this.submit({ kind: "redeem", player: p, device: dev, amount: 450 });
        }
        note = "four accounts on one device each cashed out";
        break;
      }
      case "chargeback": {
        const p = `cb-${tag}`;
        dep(p, `dev-${p}`, 1000);
        for (let i = 0; i < 5; i++) { this.advance(2000); this.submit({ kind: "play", player: p, device: `dev-${p}`, amount: 40, win: 45 }); }
        this.advance(3_600_000);
        this.submit({ kind: "redeem", player: p, device: `dev-${p}`, amount: 800 });
        this.advance(86_400_000);
        this.submit({ kind: "chargeback", player: p, device: `dev-${p}`, amount: 1000 });
        note = "card deposit reversed a day after 800 was paid out";
        break;
      }
      case "double-submit": {
        const p = `dbl-${tag}`;
        dep(p, `dev-${p}`, 300);
        const first = this.submit({ kind: "redeem", player: p, device: `dev-${p}`, amount: 250, idem: `redeem-${p}` });
        const again = this.submit({ kind: "redeem", player: p, device: `dev-${p}`, amount: 250, idem: `redeem-${p}` });
        const third = this.submit({ kind: "redeem", player: p, device: `dev-${p}`, amount: 250, idem: `redeem-${p}-retry-new-key` });
        note = `same redeem sent twice: second ${again.ok && again.replay ? "returned the first entry" : "was posted"}, paid once (${first.ok ? "first posted" : "first rejected"}); a retry with a new key was ${third.ok ? "posted" : "refused: insufficient funds"}`;
        break;
      }
    }
    return { alerts: this.rules.alerts.slice(before), note };
  }

  tamper(seq: number): boolean {
    const e = this.ledger.entries[seq];
    if (!e) return false;
    e.lines[0] = { ...e.lines[0], amount: e.lines[0].amount - 1 };
    this.version += 1;
    return true;
  }

  state() {
    const e = this.ledger.entries;
    return {
      entries: e.length,
      replays: this.replays,
      rejected: this.rejected.length,
      recent: e.slice(-12).reverse().map(brief),
      alerts: this.rules.alerts.slice(-20).reverse(),
      alertCount: this.rules.alerts.length,
      verify: this.ledger.verify(),
      head: this.ledger.head(),
      burst: this.lastBurst,
      version: this.version,
    };
  }
}

export function brief(e: Entry) {
  const main = e.lines.find((l) => l.account === `wallet:${e.player}`);
  return { seq: e.seq, id: e.id, kind: e.kind, player: e.player, device: e.device, amount: Math.abs(main?.amount ?? 0), ts: e.ts, hash: e.hash.slice(0, 12), prev: e.prev.slice(0, 12) };
}
