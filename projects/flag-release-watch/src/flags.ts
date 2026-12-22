import type { Flag, Variation } from "./types";

export interface Change {
  version: number;
  at: number;
  flag: Flag;
}

export const HISTORY = 100;

export function bucket(flagKey: string, userId: string): number {
  let h = 2166136261;
  for (const c of `${flagKey}:${userId}`) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
  return (h >>> 0) % 100;
}

export function evaluate(flag: Flag | undefined, userId: string): Variation {
  return flag?.enabled && bucket(flag.key, userId) < flag.percent ? "on" : "off";
}

export class FlagStore {
  private flags = new Map<string, Flag>();
  private history: Change[] = [];
  private listeners = new Set<(c: Change) => void>();
  version = 0;

  constructor(initial: Flag[], readonly epoch: string) {
    for (const f of initial) this.flags.set(f.key, { ...f });
  }

  list(): Flag[] {
    return [...this.flags.values()].map((f) => ({ ...f }));
  }

  get(key: string): Flag | undefined {
    const f = this.flags.get(key);
    return f && { ...f };
  }

  update(key: string, patch: { enabled?: boolean; percent?: number }): Change {
    const flag = this.flags.get(key);
    if (!flag) throw new RangeError(`unknown flag ${key}`);
    if (patch.enabled !== undefined) flag.enabled = patch.enabled;
    if (patch.percent !== undefined) {
      if (!Number.isInteger(patch.percent) || patch.percent < 0 || patch.percent > 100) {
        throw new RangeError("percent must be a whole number from 0 to 100");
      }
      flag.percent = patch.percent;
    }
    const change = { version: ++this.version, at: Date.now(), flag: { ...flag } };
    this.history.push(change);
    if (this.history.length > HISTORY) this.history.shift();
    for (const l of this.listeners) l(change);
    return change;
  }

  /** Changes after `lastId`, or null when only a full snapshot can bring the client up to date. */
  since(lastId: string | undefined): Change[] | null {
    const [epoch, raw] = (lastId ?? "").split(":");
    const seen = Number(raw);
    if (epoch !== this.epoch || !Number.isInteger(seen) || seen > this.version) return null;
    const missed = this.history.filter((c) => c.version > seen);
    return missed.length === this.version - seen ? missed : null;
  }

  subscribe(listener: (c: Change) => void): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }
}
