import { Injectable } from "@nestjs/common";
import { randomUUID } from "node:crypto";
import { ContractInput, Fault, Handler, Rejected } from "./domain";
import { Filing } from "./filing";
import { Faults } from "./partners";
import { Store } from "./store";

export const CASES: { id: string; title: string; comment: string; fault: Fault; mode: "retry" | "parallel" | "changed" }[] = [
  { id: "happy", title: "Everything answers", comment: "The only path the first version was written for.", fault: "none", mode: "retry" },
  { id: "reply-lost", title: "Signature reply is lost", comment: "A timeout does not mean nothing happened. Ask the partner before creating again.", fault: "signature-reply-lost", mode: "retry" },
  { id: "funder-down", title: "Funder is unavailable", comment: "Save each step as it finishes, so a retry starts where it stopped.", fault: "funder-unavailable", mode: "retry" },
  { id: "crash", title: "Process stops after the funder call", comment: "What we saved can be behind what the partner did. Recovery must cope with that.", fault: "crash-after-funder", mode: "retry" },
  { id: "parallel", title: "Same request twice at once", comment: "Reading then writing is a race. A unique index and a lock decide who files.", fault: "none", mode: "parallel" },
  { id: "changed", title: "Same key, different amount", comment: "Do not silently accept or overwrite. Refuse and say which contract holds the key.", fault: "none", mode: "changed" },
];

export interface Result { contracts: number; envelopes: number; funderFiles: number; invoices: number; ok: boolean; answers: number[] }

const SAMPLE: ContractInput = {
  cfaRef: "CFA-REVIEW-1", apprentice: "Test Apprentice", employer: "Test Employer", diploma: "BTS SIO",
  funder: "OPCO Exemple", amountCents: 833_333, startDate: "2026-09-01",
};

@Injectable()
export class Review {
  constructor(private readonly store: Store, private readonly filing: Filing) {}

  /** The client behaves like a management software: it sends again once when it gets no success. */
  async one(handler: Handler, id: string): Promise<Result> {
    const test = CASES.find((c) => c.id === id);
    if (!test) throw new Rejected(404, "No such case");
    const visitor = `review:${randomUUID()}`;
    const faults = new Faults(test.fault);
    const key = `review-${randomUUID()}`;
    const send = async (input: ContractInput) => {
      try { return (await this.filing.intake(visitor, handler, key, input, faults)).http; }
      catch (e) { if (e instanceof Rejected) return e.http; throw e; }
    };
    try {
      let answers: number[];
      if (test.mode === "parallel") {
        answers = await Promise.all([send(SAMPLE), send(SAMPLE)]);
      } else {
        answers = [await send(SAMPLE)];
        if (test.mode === "changed") answers.push(await send({ ...SAMPLE, amountCents: 900_000 }));
        else if (answers[0] >= 300) answers.push(await send(SAMPLE));
      }
      const [contracts, envelopes, funderFiles, invoices, filed] = await Promise.all([
        this.store.contracts.countDocuments({ visitor }), this.store.envelopes.countDocuments({ visitor }),
        this.store.funderFiles.countDocuments({ visitor }), this.store.invoices.countDocuments({ visitor }),
        this.store.contracts.countDocuments({ visitor, status: "filed" }),
      ]);
      const ok = contracts === 1 && filed === 1 && envelopes === 1 && funderFiles === 1 && invoices === 3;
      return { contracts, envelopes, funderFiles, invoices, ok, answers };
    } finally {
      await this.store.clear(visitor);
    }
  }

  async all() {
    const rows = [];
    for (const c of CASES) rows.push({ id: c.id, title: c.title, comment: c.comment, v1: await this.one("v1", c.id), v2: await this.one("v2", c.id) });
    return rows;
  }
}
