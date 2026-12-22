import { evaluate } from "./flags";
import type { SdkClient } from "./sdk";
import type { Event } from "./warehouse";
import type { Flag } from "./types";

interface Behaviour {
  error: { on: number; off: number };
  used: number;
  latency: { on: number; off: number };
}

// The invented truth the screen has to discover: checkout is broken, reorder is ignored, suggestions are fine.
export const BEHAVIOUR: Record<string, Behaviour> = {
  "new-checkout": { error: { on: 0.09, off: 0.01 }, used: 0.62, latency: { on: 640, off: 310 } },
  "search-suggestions": { error: { on: 0.01, off: 0.01 }, used: 0.41, latency: { on: 180, off: 175 } },
  "one-tap-reorder": { error: { on: 0.012, off: 0.012 }, used: 0.015, latency: { on: 220, off: 215 } },
};

export const INITIAL_FLAGS: Flag[] = [
  { key: "new-checkout", name: "New checkout page", enabled: true, percent: 30 },
  { key: "search-suggestions", name: "Search suggestions", enabled: true, percent: 50 },
  { key: "one-tap-reorder", name: "One-tap reorder button", enabled: true, percent: 50 },
];

export function random(seed: number): () => number {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function visit(userId: string, ts: number, flags: (key: string) => Flag | undefined, rnd: () => number): Event[] {
  const events: Event[] = [];
  for (const [flag_key, b] of Object.entries(BEHAVIOUR)) {
    const variation = evaluate(flags(flag_key), userId);
    const add = (name: Event["name"], value = 1) => events.push({ ts, user_id: userId, flag_key, variation, name, value });
    add("exposure");
    add("latency_ms", Math.round(b.latency[variation] * (0.7 + 0.6 * rnd())));
    const failed = rnd() < b.error[variation];
    if (failed) add("error");
    if (variation === "on" && rnd() < b.used) add("feature_used");
    if (!failed && rnd() < 0.08) add("purchase");
  }
  return events;
}

export const clientFlags = (client: SdkClient) => (key: string) => client.flags.get(key);
