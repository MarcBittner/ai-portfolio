import { analyse } from "./analysis";
import { Gateway } from "./gateway";
import { totalCents } from "./pricing";
import { Store } from "./store";
import type { Booking, Fix, Health, Proof, Provider, Release, Scenario, State } from "./types";

const CATALOG: { kind: Booking["kind"]; title: string; unitCents: number }[] = [
  { kind: "Event tickets", title: "Riverside Jazz Weekend pass", unitCents: 14999 },
  { kind: "Hotel stay", title: "Harbourfront Hotel, 2 nights", unitCents: 38899 },
  { kind: "Tour", title: "Old Town food walk", unitCents: 6499 },
  { kind: "Event tickets", title: "Summit Developer Conference", unitCents: 49995 },
  { kind: "Tour", title: "Canyon day trip", unitCents: 12345 },
  { kind: "Event tickets", title: "Championship final, lower tier", unitCents: 22555 },
];
export const TARGET_PCT = 98;
export const BOOKING_COUNT = 240;

export class Platform {
  readonly store = new Store();
  gateway = new Gateway();
  scenario: Scenario = "bad-release";
  release: Release = "2.15";
  route: Provider | "split" = "split";
  log: string[] = [];

  constructor() {
    this.reset("bad-release");
  }

  reset(scenario: Scenario): void {
    this.scenario = scenario;
    this.release = scenario === "bad-release" ? "2.15" : "2.14";
    this.route = "split";
    this.gateway = new Gateway();
    this.gateway.degraded = scenario === "provider-timeout" ? "Northbank Pay" : null;
    this.store.clear();
    this.log = [];
    for (let i = 0; i < BOOKING_COUNT; i++) this.checkout(i);
    this.log.push(
      scenario === "bad-release"
        ? "Release 2.15 of checkout is live. Alert: booking success is below target."
        : "Alert: booking success is below target.",
    );
  }

  private checkout(i: number): void {
    const item = CATALOG[i % CATALOG.length];
    const travellers = [2, 1, 2, 3, 2, 1, 4, 2, 5, 1, 2, 2][i % 12];
    const provider: Provider = this.route === "split" ? (i % 3 === 2 ? "Harbor Pay" : "Northbank Pay") : this.route;
    const booking: Booking = {
      id: `BK-${1001 + i}`,
      kind: item.kind,
      title: item.title,
      travellers,
      provider,
      release: this.release,
      totalCents: totalCents(item.unitCents, travellers, this.release),
      status: "failed",
      error: null,
      attempts: 0,
    };
    this.store.insert(booking, item.unitCents);
    this.attempt(booking);
  }

  private attempt(b: Booking): void {
    const r = this.gateway.charge(b.provider, b.id, b.totalCents);
    b.attempts += 1;
    b.status = r.ok ? "confirmed" : r.unknown ? "unknown" : "failed";
    b.error = r.ok ? null : r.error;
    this.store.update(b);
  }

  health(): Health {
    const all = this.store.all();
    const confirmed = all.filter((b) => b.status === "confirmed").length;
    const stuck = all.filter((b) => b.status !== "confirmed");
    return {
      bookings: all.length,
      confirmed,
      successPct: Math.floor((confirmed / all.length) * 1000) / 10,
      targetPct: TARGET_PCT,
      stuckCents: Math.round(stuck.reduce((s, b) => s + b.totalCents, 0)),
      doubleCharges: this.gateway.doubleCharged(),
      paidNotConfirmed: stuck.filter((b) => this.gateway.find(b.provider, b.id)).length,
    };
  }

  state(): State {
    return {
      scenario: this.scenario,
      release: this.release,
      route: this.route,
      health: this.health(),
      stuck: this.store.all().filter((b) => b.status !== "confirmed"),
      log: this.log,
    };
  }

  analysis() {
    return analyse(this.store.all());
  }

  /** Replays one stuck booking against the current setup and against the proposed fix, on a throwaway gateway. */
  prove(): Proof | null {
    const { fix } = this.analysis();
    const b = this.store.all().find((x) => x.status !== "confirmed");
    if (!b || !fix) return null;
    const unit = this.store.unitCents(b.id);
    const run = (label: string, release: Release, provider: Provider) => {
      const sandbox = new Gateway();
      sandbox.degraded = this.gateway.degraded;
      const r = sandbox.charge(provider, "TEST-1", totalCents(unit, b.travellers, release));
      return { label, passed: r.ok, detail: r.ok ? "charge accepted" : r.error };
    };
    const after =
      fix.id === "rollback"
        ? run(`With the fix: release 2.14, ${b.provider}`, "2.14", b.provider)
        : run(`With the fix: release ${this.release}, Harbor Pay`, this.release, "Harbor Pay");
    return { booking: b.id, runs: [run(`Today: release ${this.release}, ${b.provider}`, this.release, b.provider), after] };
  }

  apply(id: Fix["id"]): boolean {
    if (this.analysis().fix?.id !== id) return false;
    if (id === "rollback") {
      this.release = "2.14";
      this.log.push("Rolled back checkout to release 2.14.");
    } else {
      this.route = "Harbor Pay";
      this.log.push("New charges now go to Harbor Pay.");
    }
    return true;
  }

  fixApplied(): boolean {
    return this.scenario === "bad-release" ? this.release === "2.14" : this.route === "Harbor Pay";
  }

  /**
   * Finishes stuck bookings. A booking with an unknown result is first looked up at the provider that
   * was asked; it is charged somewhere else only when that provider has no charge for it.
   * `checkFirst: false` shows what a blind retry does.
   */
  recover(checkFirst = true): { confirmed: number; alreadyPaid: number } {
    let confirmed = 0;
    let alreadyPaid = 0;
    for (const b of this.store.all()) {
      if (b.status === "confirmed") continue;
      if (checkFirst && this.gateway.find(b.provider, b.id)) {
        b.status = "confirmed";
        b.error = null;
        this.store.update(b);
        alreadyPaid += 1;
      } else {
        b.release = this.release;
        b.totalCents = totalCents(this.store.unitCents(b.id), b.travellers, this.release);
        if (this.route !== "split") b.provider = this.route;
        this.attempt(b);
        if ((b.status as string) !== "confirmed") continue;
      }
      confirmed += 1;
    }
    this.log.push(`Recovery run: ${confirmed} bookings confirmed, ${alreadyPaid} of them already paid and not charged again${checkFirst ? "" : " (old provider not checked)"}.`);
    return { confirmed, alreadyPaid };
  }
}
