import { Injectable } from "@nestjs/common";
import { STEPS } from "./domain";
import { Store } from "./store";

export interface Alert { kind: "stuck" | "unrecorded" | "duplicate"; cfaRef: string; contractId: string; detail: string; resumable: boolean }

@Injectable()
export class Watch {
  constructor(private readonly store: Store) {}

  /** Compares our records with what the partners hold, before a training centre has to phone. */
  async check(visitor: string): Promise<Alert[]> {
    const [contracts, envelopes, files] = await Promise.all([
      this.store.contracts.find({ visitor }).sort({ createdAt: 1 }).toArray(),
      this.store.envelopes.find({ visitor }).toArray(),
      this.store.funderFiles.find({ visitor }).toArray(),
    ]);
    const alerts: Alert[] = [];
    const byId = new Map(contracts.map((c) => [c._id, c]));
    for (const c of contracts) {
      if (c.status === "filed") continue;
      const step = STEPS.find((s) => c.steps[s].state !== "done")!;
      const why = c.handler === "v1" ? "version 1 saved no step" : `stopped at ${step}: ${c.steps[step].note ?? "no result saved"}`;
      alerts.push({ kind: "stuck", cfaRef: c.cfaRef, contractId: c._id, detail: why, resumable: c.handler === "v2" });
    }
    for (const [name, list, step] of [["signature envelope", envelopes, "signature"], ["funder file", files, "funding"]] as const) {
      const perRef = new Map<string, string[]>();
      for (const r of list) {
        perRef.set(r.cfaRef, [...(perRef.get(r.cfaRef) ?? []), r._id]);
        const c = byId.get(r.externalRef);
        if (c && c.steps[step].ref !== r._id) {
          alerts.push({ kind: "unrecorded", cfaRef: r.cfaRef, contractId: c._id, detail: `partner holds ${name} ${r._id}, our record does not show it`, resumable: c.handler === "v2" });
        }
      }
      for (const [cfaRef, ids] of perRef) {
        if (ids.length > 1) alerts.push({ kind: "duplicate", cfaRef, contractId: "", detail: `${ids.length} ${name}s for one contract: ${ids.join(", ")}`, resumable: false });
      }
    }
    return alerts;
  }
}
