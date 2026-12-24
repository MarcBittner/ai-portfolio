import type pg from "pg";
import { dropSchemas } from "./db";
import { AiBudget, Desk } from "./desk";
import type { Model } from "./wording";

export const DESK_ID = /^[0-9a-f]{32}$/;

/** One desk for each browser. There is a fixed number of schemas; a new visitor gets a free one, or the longest unused one, cleared. */
export class Desks {
  private readonly open = new Map<string, { desk: Desk; ready: Promise<unknown> }>();
  private readonly budget = new AiBudget();
  constructor(private readonly pool: pg.Pool, private readonly model: Model | null, private readonly most = 24) {}

  async of(id: string): Promise<{ desk: Desk; fresh: boolean }> {
    const known = this.open.get(id);
    const mine = known ?? this.make();
    this.open.delete(id); // a Map keeps the order of insertion, so the longest unused desk is the first one
    this.open.set(id, mine);
    try {
      await mine.ready;
    } catch (e) {
      if (this.open.get(id) === mine) this.open.delete(id);
      throw e;
    }
    return { desk: mine.desk, fresh: !known };
  }

  private make() {
    if (this.open.size >= this.most) {
      const [old, { desk }] = [...this.open][0]!;
      desk.closed = true;
      this.open.delete(old);
    }
    const used = new Set([...this.open.values()].map((o) => o.desk.schema));
    let n = 1;
    while (used.has(`callback_desk_${n}`)) n++;
    const desk = new Desk(this.pool, this.model, `callback_desk_${n}`, this.budget);
    return { desk, ready: desk.reset() };
  }

  /** Desks do not outlive the server: after a restart nobody could say which are still in use. */
  async clear(): Promise<void> {
    this.open.clear();
    await dropSchemas(this.pool, "callback_desk_");
  }
}
