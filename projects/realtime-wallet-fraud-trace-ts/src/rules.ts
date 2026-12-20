import type { Entry } from "./ledger.ts";

export type Severity = "high" | "medium";

export interface Alert {
  id: string;
  rule: "play-velocity" | "cashout-without-play" | "shared-device-ring" | "chargeback-after-redeem" | "rtp-outlier";
  severity: Severity;
  player: string;
  summary: string;
  evidence: string[];
  seq: number;
}

export const LIMITS = {
  playsPerSecond: 20,
  washWindowMs: 600_000,
  washRedeemShare: 0.9,
  ringPlayers: 3,
  rtpMinPlays: 30,
  rtpMax: 1.4,
};

interface PlayerState {
  deposited: number;
  wagered: number;
  won: number;
  plays: number;
  redeemed: number;
  firstDepositTs: number;
  depositIds: string[];
  playTimes: number[];
  playIds: string[];
  redeemIds: string[];
}

const fresh = (): PlayerState => ({ deposited: 0, wagered: 0, won: 0, plays: 0, redeemed: 0, firstDepositTs: 0, depositIds: [], playTimes: [], playIds: [], redeemIds: [] });

export class FraudRules {
  readonly alerts: Alert[] = [];
  private players = new Map<string, PlayerState>();
  private deviceOwners = new Map<string, Set<string>>();
  private deviceRedeemers = new Map<string, Set<string>>();
  private deviceIds = new Map<string, string[]>();
  private fired = new Set<string>();

  private raise(a: Omit<Alert, "id">): Alert | null {
    const key = `${a.rule}:${a.player}`;
    if (this.fired.has(key)) return null;
    this.fired.add(key);
    const alert = { ...a, id: `alert-${this.alerts.length + 1}` };
    this.alerts.push(alert);
    return alert;
  }

  observe(e: Entry, amount: number): Alert[] {
    const out: Alert[] = [];
    const push = (a: Alert | null) => { if (a) out.push(a); };
    const s = this.players.get(e.player) ?? fresh();
    this.players.set(e.player, s);
    const owners = this.deviceOwners.get(e.device) ?? new Set();
    owners.add(e.player);
    this.deviceOwners.set(e.device, owners);

    if (e.kind === "deposit") {
      if (s.deposited === 0) s.firstDepositTs = e.ts;
      s.deposited += amount;
      s.depositIds.push(e.id);
    } else if (e.kind === "play") {
      const win = e.lines.filter((l) => l.account === `wallet:${e.player}` && l.amount > 0).reduce((t, l) => t + l.amount, 0);
      s.plays += 1;
      s.wagered += amount;
      s.won += win;
      s.playTimes.push(e.ts);
      s.playIds.push(e.id);
      const inWindow = s.playTimes.filter((t) => t > e.ts - 1000);
      s.playTimes = inWindow;
      if (inWindow.length > LIMITS.playsPerSecond) {
        push(this.raise({ rule: "play-velocity", severity: "medium", player: e.player, seq: e.seq, summary: `${inWindow.length} plays inside one second, above the ${LIMITS.playsPerSecond} a human or normal client sends`, evidence: s.playIds.slice(-3) }));
      }
      if (s.plays >= LIMITS.rtpMinPlays && s.won / s.wagered > LIMITS.rtpMax) {
        push(this.raise({ rule: "rtp-outlier", severity: "medium", player: e.player, seq: e.seq, summary: `${s.plays} plays returned ${(s.won / s.wagered * 100).toFixed(0)}% of the amount staked, far above what the game pays`, evidence: s.playIds.slice(-3) }));
      }
    } else if (e.kind === "redeem") {
      s.redeemed += amount;
      s.redeemIds.push(e.id);
      const washed = s.deposited > 0 && e.ts - s.firstDepositTs <= LIMITS.washWindowMs && s.wagered < s.deposited && s.redeemed >= s.deposited * LIMITS.washRedeemShare;
      if (washed) {
        push(this.raise({ rule: "cashout-without-play", severity: "high", player: e.player, seq: e.seq, summary: `redeemed ${s.redeemed} of ${s.deposited} deposited after staking only ${s.wagered}: money moved through the game with no play`, evidence: [...s.depositIds.slice(0, 2), e.id] }));
      }
      const red = this.deviceRedeemers.get(e.device) ?? new Set();
      red.add(e.player);
      this.deviceRedeemers.set(e.device, red);
      const ids = this.deviceIds.get(e.device) ?? [];
      ids.push(e.id);
      this.deviceIds.set(e.device, ids);
      if (red.size >= LIMITS.ringPlayers) {
        for (const p of red) {
          push(this.raise({ rule: "shared-device-ring", severity: "high", player: p, seq: e.seq, summary: `${red.size} accounts redeemed from device ${e.device}`, evidence: ids.slice(-LIMITS.ringPlayers) }));
        }
      }
    } else {
      if (s.redeemed > 0) {
        push(this.raise({ rule: "chargeback-after-redeem", severity: "high", player: e.player, seq: e.seq, summary: `card payment reversed after ${s.redeemed} had already been paid out`, evidence: [...s.depositIds.slice(0, 1), ...s.redeemIds.slice(-1), e.id] }));
      }
    }
    return out;
  }
}
