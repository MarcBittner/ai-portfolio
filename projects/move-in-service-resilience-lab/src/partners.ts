import { mulberry32 } from "./rng.ts";
import { sleep } from "./resilience.ts";
import type { PartnerPort, RunConfig, Task } from "./types.ts";

const BASE_MS: Record<Task, number> = { power: 30, internet: 40, insurance: 25, filters: 15, pest: 20 };
export const OUTAGE_HANG_MS = 400;
export const LOST_REPLY_MS = 300;

export class SimulatedPartners implements PartnerPort {
  readonly charges = new Map<string, number>();
  readonly calls = new Map<Task, number>();
  readonly failures = new Map<Task, number>();
  private readonly byKey = new Map<string, string>();
  private readonly rand: () => number;
  private readonly cfg: Pick<RunConfig, "outage" | "lostReply" | "idempotency" | "seed">;

  constructor(cfg: Pick<RunConfig, "outage" | "lostReply" | "idempotency" | "seed">) {
    this.cfg = cfg;
    this.rand = mulberry32(cfg.seed);
  }

  async call(task: Task, moveInId: string, idempotencyKey: string): Promise<{ ref: string }> {
    this.calls.set(task, (this.calls.get(task) ?? 0) + 1);
    const jitter = this.rand() * BASE_MS[task] * 0.5;
    if (this.cfg.outage === task) {
      await sleep(OUTAGE_HANG_MS);
      this.failures.set(task, (this.failures.get(task) ?? 0) + 1);
      throw new Error(`${task} partner unavailable`);
    }
    const logical = `${moveInId}:${task}`;
    const replay = this.cfg.idempotency ? this.byKey.get(idempotencyKey) : undefined;
    if (replay) {
      await sleep(5);
      return { ref: replay };
    }
    await sleep(BASE_MS[task] + jitter);
    const ref = `${task}-${moveInId}`;
    const n = (this.charges.get(logical) ?? 0) + 1;
    this.charges.set(logical, n);
    if (this.cfg.idempotency) this.byKey.set(idempotencyKey, ref);
    if (this.cfg.lostReply && task === "power" && n === 1 && Number(moveInId.slice(2)) % 4 === 0) await sleep(LOST_REPLY_MS);
    return { ref };
  }

  duplicateCharges(): number {
    let n = 0;
    for (const c of this.charges.values()) if (c > 1) n += c - 1;
    return n;
  }
}
