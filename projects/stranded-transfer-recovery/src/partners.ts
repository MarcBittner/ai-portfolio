import type { DatabaseSync } from "node:sqlite";
import type { Behaviour, Partner } from "./types.js";

export class PartnerTimeout extends Error {}
export class WorkerCrash extends Error {}

export type Answer = "paid" | "rejected";

/** Stands in for two off-ramp APIs. Its table is their record, which we can only learn by asking. */
export class Partners {
  constructor(private db: DatabaseSync) {}

  /** Idempotent: a repeated key never pays again, it returns what happened the first time. */
  async submit(partner: Partner, transferId: string, key: string, behaviour: Behaviour): Promise<Answer> {
    const row = this.db.prepare("SELECT status FROM partner_requests WHERE key = ?").get(key) as
      | { status: Answer | null }
      | undefined;
    if (row) {
      const status = row.status ?? "paid";
      this.db.prepare("UPDATE partner_requests SET status = ?, attempts = attempts + 1 WHERE key = ?").run(status, key);
      return status;
    }
    const act: Behaviour = partner === "A" ? behaviour : "pays";
    const status: Answer | null =
      act === "timeout_lost" ? null : act === "rejects" || act === "timeout_rejected" ? "rejected" : "paid";
    this.db
      .prepare("INSERT INTO partner_requests (key, partner, transfer_id, status, attempts) VALUES (?, ?, ?, ?, ?)")
      .run(key, partner, transferId, status, status ? 1 : 0);
    if (act === "crash") throw new WorkerCrash();
    if (act.startsWith("timeout")) throw new PartnerTimeout();
    return status!;
  }

  async status(key: string): Promise<Answer | "not_found"> {
    const row = this.db.prepare("SELECT status FROM partner_requests WHERE key = ?").get(key) as
      | { status: Answer | null }
      | undefined;
    return row?.status ?? "not_found";
  }
}
