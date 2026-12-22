import { FlagStore, type Change } from "./flags";
import { SdkClient, type Applied } from "./sdk";
import { BEHAVIOUR, INITIAL_FLAGS, clientFlags, random, visit } from "./traffic";
import type { Delivery, State } from "./types";
import { judge } from "./verdict";
import { Warehouse, type Event } from "./warehouse";

export const WINDOW_MS = 60_000;
export const CLIENTS = 40;
const TICK_MS = 250;
const USERS_PER_TICK = 20;
const BUCKETS = 24;
const BUCKET_MS = 5_000;

interface Sent extends Delivery {
  latencies: number[];
}

const describe = (c: Change) =>
  `${c.flag.name}: ${c.flag.enabled ? `on for ${c.flag.percent}% of users` : "turned off"}`;

export class Demo {
  store!: FlagStore;
  warehouse!: Warehouse;
  clients: SdkClient[] = [];
  autoOff = false;
  private sent: Sent[] = [];
  private rnd = random(7);
  private users = 0;
  private timer: NodeJS.Timeout | null = null;
  private ticks = 0;
  private releases: State["releases"] | null = null;
  private unsubscribe = () => {};

  reset(now = Date.now()): void {
    this.unsubscribe();
    this.store = new FlagStore(INITIAL_FLAGS, `${now}-${Math.floor(Math.random() * 1e6)}`);
    this.warehouse = new Warehouse();
    this.autoOff = false;
    this.sent = [];
    this.releases = null;
    this.rnd = random(7);
    this.unsubscribe = this.store.subscribe((c) => {
      this.sent = [
        { version: c.version, change: describe(c), received: 0, slowestMs: null, medianMs: null, afterReconnect: 0, latencies: [] },
        ...this.sent,
      ].slice(0, 4);
    });
    const events: Event[] = [];
    const flags = (key: string) => this.store.get(key);
    for (let ts = now - BUCKETS * BUCKET_MS; ts < now; ts += TICK_MS) {
      for (let i = 0; i < USERS_PER_TICK; i++) events.push(...visit(`u${++this.users}`, ts, flags, this.rnd));
    }
    this.warehouse.ingest(events);
  }

  start(streamUrl: string): void {
    this.stop();
    this.clients = Array.from({ length: CLIENTS }, () => new SdkClient(streamUrl, (a) => this.applied(a)));
    for (const c of this.clients) c.connect();
    this.timer = setInterval(() => this.tick(), TICK_MS);
  }

  stop(): void {
    if (this.timer) clearInterval(this.timer);
    for (const c of this.clients) c.stop();
    this.clients = [];
  }

  private applied(a: Applied): void {
    const d = this.sent.find((s) => s.version === a.version);
    if (!d) return;
    d.received++;
    if (a.replay) d.afterReconnect++;
    else {
      d.latencies.push(Date.now() - a.at);
      const sorted = [...d.latencies].sort((x, y) => x - y);
      d.slowestMs = sorted[sorted.length - 1];
      d.medianMs = sorted[Math.floor(sorted.length / 2)];
    }
  }

  private tick(): void {
    const ts = Date.now();
    const events: Event[] = [];
    // Each visit is evaluated by one SDK client's own copy, so a client that missed a change still serves the old value.
    for (let i = 0; i < USERS_PER_TICK; i++) {
      const id = ++this.users;
      const client = this.clients[id % this.clients.length];
      events.push(...visit(`u${id}`, ts, clientFlags(client), this.rnd));
    }
    this.warehouse.ingest(events);
    if (++this.ticks % 4 === 0) {
      this.warehouse.prune(ts - BUCKETS * BUCKET_MS - 1000);
      this.releases = null;
      if (this.autoOff) this.guard();
    }
  }

  guard(): void {
    for (const [key, release] of Object.entries(this.state().releases)) {
      if (release.health === "broken" && this.store.get(key)?.enabled) {
        this.store.update(key, { enabled: false });
        this.sent[0].change += " (automatically: errors were up)";
      }
    }
  }

  cut(count = 10, offlineMs = 6000): void {
    for (const c of this.clients.slice(0, count)) c.cut(offlineMs);
  }

  state(now = Date.now()): State {
    return {
      version: this.store.version,
      flags: this.store.list(),
      releases: (this.releases ??= this.measure(now)),
      fleet: {
        total: this.clients.length,
        connected: this.clients.filter((c) => c.connected).length,
        current: this.clients.filter((c) => c.version === this.store.version).length,
        deliveries: this.sent.map(({ latencies: _, ...d }) => d),
      },
      autoOff: this.autoOff,
    };
  }

  // Cached between ticks: these queries block the event loop, which would delay flag delivery.
  private measure(now: number): State["releases"] {
    const releases: State["releases"] = {};
    for (const key of Object.keys(BEHAVIOUR)) {
      const arms = this.warehouse.arms(key, now - WINDOW_MS);
      releases[key] = {
        arms,
        ...judge(arms.on, arms.off),
        series: this.warehouse.series(key, now - BUCKETS * BUCKET_MS, BUCKET_MS, BUCKETS),
      };
    }
    return releases;
  }

  setAutoOff(on: boolean): void {
    this.autoOff = on;
    if (on) this.guard();
  }
}
