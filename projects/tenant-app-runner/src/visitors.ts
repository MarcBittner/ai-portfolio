import { randomUUID } from "node:crypto";

const IDLE_MS = 2 * 60 * 60 * 1000;

/** One entry per visitor, in memory. Idle entries go first; `gone` runs for each one dropped. */
export class Visitors<T> {
  private all = new Map<string, { data: T; seen: number }>();

  constructor(private max: number, private fresh: () => T, private gone: (data: T) => void) {}

  find(id: string | undefined): T | undefined {
    const v = id ? this.all.get(id) : undefined;
    if (!v) return undefined;
    // Re-inserting keeps the map ordered from longest idle to most recent.
    this.all.delete(id!);
    this.all.set(id!, { data: v.data, seen: Date.now() });
    return v.data;
  }

  create() {
    for (const [id, v] of this.all) {
      if (this.all.size < this.max && Date.now() - v.seen < IDLE_MS) break;
      this.all.delete(id);
      this.gone(v.data);
    }
    const id = randomUUID();
    const data = this.fresh();
    this.all.set(id, { data, seen: Date.now() });
    return { id, data };
  }
}
