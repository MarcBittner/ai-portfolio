import { randomUUID } from "node:crypto";
import { triage } from "./triage.ts";
import type { Triage } from "./triage.ts";

export interface Item {
  id: string;
  key: string;
  alias: string;
  age: number;
  excerpt: string;
  triage: Triage;
  status: "open" | "acknowledged";
  createdAt: number;
}

export interface Event {
  seq: number;
  at: number;
  type: "received" | "triaged" | "duplicate" | "paged-on-call" | "acknowledged";
  itemId: string;
  detail: string;
}

export interface Metrics {
  received: number;
  duplicates: number;
  byRoute: Record<string, number>;
  pages: number;
  acknowledged: number;
  p95TriageMs: number;
}

const MAX_ITEMS = 200;

export class Store {
  items = new Map<string, Item>();
  byKey = new Map<string, string>();
  events: Event[] = [];
  private durations: number[] = [];
  private counts = { received: 0, duplicates: 0, pages: 0, acknowledged: 0 };
  private routes: Record<string, number> = {};
  now: () => number;

  constructor(now: () => number = Date.now) {
    this.now = now;
  }

  private log(type: Event["type"], itemId: string, detail: string) {
    this.events.push({ seq: this.events.length + 1, at: this.now(), type, itemId, detail });
    if (this.events.length > 1000) this.events.shift();
  }

  submit(input: { key: string; alias: string; age: number; text: string }): { item: Item; duplicate: boolean } {
    const known = this.byKey.get(input.key);
    if (known) {
      this.counts.duplicates++;
      this.log("duplicate", known, "same idempotency key, no new work created");
      return { item: this.items.get(known)!, duplicate: true };
    }
    const t0 = performance.now();
    this.counts.received++;
    const id = randomUUID().slice(0, 8);
    this.log("received", id, `age ${input.age}, ${input.text.length} chars (text not logged)`);
    const result = triage(input.text, input.age);
    const item: Item = {
      id,
      key: input.key,
      alias: input.alias.slice(0, 24) || "anonymous",
      age: input.age,
      excerpt: input.text.slice(0, 60),
      triage: result,
      status: "open",
      createdAt: this.now(),
    };
    this.items.set(id, item);
    this.byKey.set(input.key, id);
    while (this.items.size > MAX_ITEMS) {
      const first = this.items.keys().next().value as string;
      this.byKey.delete(this.items.get(first)!.key);
      this.items.delete(first);
    }
    this.routes[result.route] = (this.routes[result.route] ?? 0) + 1;
    this.log("triaged", id, `${result.level} -> ${result.route}; ${result.reasons.join("; ") || "no rule"}`);
    if (result.route === "crisis-handoff") {
      this.counts.pages++;
      this.log("paged-on-call", id, `on-call clinician paged, respond within ${result.slaMinutes} min`);
    }
    this.durations.push(performance.now() - t0);
    if (this.durations.length > 500) this.durations.shift();
    return { item, duplicate: false };
  }

  acknowledge(id: string): Item | undefined {
    const item = this.items.get(id);
    if (!item) return undefined;
    if (item.status === "open") {
      item.status = "acknowledged";
      this.counts.acknowledged++;
      this.log("acknowledged", id, `by on-call after ${Math.round((this.now() - item.createdAt) / 1000)}s`);
    }
    return item;
  }

  queue(): Item[] {
    const rank = { urgent: 0, high: 1, routine: 2 } as const;
    return [...this.items.values()]
      .filter((i) => i.triage.route !== "self-guided")
      .sort((a, b) => rank[a.triage.level] - rank[b.triage.level] || a.createdAt - b.createdAt);
  }

  metrics(): Metrics {
    const d = [...this.durations].sort((a, b) => a - b);
    const p95 = d.length ? d[Math.min(d.length - 1, Math.floor(d.length * 0.95))] : 0;
    return { ...this.counts, byRoute: { ...this.routes }, p95TriageMs: Math.round(p95 * 100) / 100 };
  }
}
