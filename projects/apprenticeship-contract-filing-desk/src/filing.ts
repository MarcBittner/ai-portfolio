import { Injectable } from "@nestjs/common";
import { randomUUID } from "node:crypto";
import { MongoServerError } from "mongodb";
import { Contract, ContractInput, Handler, Rejected, STEPS, StepName, bodyHash, freshSteps, instalments } from "./domain";
import { Faults, Partner, PartnerRefused, PartnerTimeout, ProcessCrashed } from "./partners";
import { Store } from "./store";

export interface Outcome { http: number; id: string; message: string }

@Injectable()
export class Filing {
  constructor(private readonly store: Store) {}

  private signature() { return new Partner(this.store.envelopes, "ENV", "signature-reply-lost", null); }
  private funder() { return new Partner(this.store.funderFiles, "OPCO", null, "funder-unavailable"); }

  intake(visitor: string, handler: Handler, key: string, input: ContractInput, faults: Faults) {
    return handler === "v1" ? this.intakeV1(visitor, input, faults) : this.intakeV2(visitor, key, input, faults);
  }

  private newContract(visitor: string, handler: Handler, input: ContractInput): Contract {
    return {
      _id: `CTR-${randomUUID().slice(0, 8)}`, visitor, handler, ...input, bodyHash: bodyHash(input),
      status: "received", steps: freshSteps(), log: [], createdAt: new Date(),
    };
  }

  /** The first version: every call in a row, the result saved once at the end. Kept for the review screen. */
  private async intakeV1(visitor: string, input: ContractInput, faults: Faults): Promise<Outcome> {
    const c = this.newContract(visitor, "v1", input);
    await this.store.contracts.insertOne(c);
    try {
      const envelope = await this.signature().create(visitor, c._id, c.cfaRef, faults);
      const file = await this.funder().create(visitor, c._id, c.cfaRef, faults);
      if (faults.take("crash-after-funder")) throw new ProcessCrashed("the process stopped before saving");
      await this.store.invoices.insertMany(instalments(c.amountCents).map((amountCents, i) => (
        { _id: randomUUID(), visitor, contractId: c._id, cfaRef: c.cfaRef, n: i + 1, amountCents, createdAt: new Date() })));
      const at = new Date();
      await this.store.contracts.updateOne({ _id: c._id }, { $set: {
        status: "filed",
        "steps.convention": { state: "done", at }, "steps.signature": { state: "done", ref: envelope._id, at },
        "steps.funding": { state: "done", ref: file._id, at }, "steps.billing": { state: "done", at },
      } });
      return { http: 201, id: c._id, message: "Filed" };
    } catch (e) {
      return { http: e instanceof ProcessCrashed ? 500 : 424, id: c._id, message: (e as Error).message };
    }
  }

  private async intakeV2(visitor: string, key: string, input: ContractInput, faults: Faults): Promise<Outcome> {
    if (!/^[\w.:-]{8,100}$/.test(key)) throw new Rejected(422, "Idempotency-Key header: 8 to 100 letters, digits or . : - _");
    let c = this.newContract(visitor, "v2", input);
    c.intakeKey = key;
    try {
      await this.store.contracts.insertOne(c);
    } catch (e) {
      if (!(e instanceof MongoServerError && e.code === 11000)) throw e;
      const first = await this.store.contracts.findOne({ visitor, intakeKey: key });
      if (!first) throw e;
      if (first.bodyHash !== c.bodyHash) throw new Rejected(409, `This key was already used for a different contract (${first._id}). Nothing changed.`);
      if (first.status === "filed") return { http: 200, id: first._id, message: "Already filed, same answer as the first time" };
      c = first;
    }
    return this.run(visitor, c._id, faults);
  }

  /** Every step asks first and records after, so it is safe to start over from any point. */
  async run(visitor: string, id: string, faults: Faults): Promise<Outcome> {
    const release = await this.store.lock(`${visitor}:${id}`);
    if (!release) return { http: 202, id, message: "Another request is filing this contract right now" };
    const request = `req-${randomUUID().slice(0, 6)}`;
    try {
      const c = await this.store.contracts.findOne({ _id: id, visitor });
      if (!c) throw new Rejected(404, "No such contract");
      if (c.handler !== "v2") throw new Rejected(409, "A version 1 contract cannot be resumed: it has no record of which calls went through");
      for (const step of STEPS) {
        if (c.steps[step].state === "done") continue;
        await this.mark(id, step, "doing", request, `${step}: started`);
        try {
          const ref = await this.perform(c, step, faults);
          await this.mark(id, step, "done", request, ref.log, ref.ref);
        } catch (e) {
          if (e instanceof ProcessCrashed) return { http: 500, id, message: e.message };
          if (!(e instanceof PartnerTimeout || e instanceof PartnerRefused)) throw e;
          await this.mark(id, step, "failed", request, `${step}: ${e.message}`, undefined, e.message);
          return { http: 424, id, message: e.message };
        }
      }
      await this.store.contracts.updateOne({ _id: id }, { $set: { status: "filed" } });
      return { http: 201, id, message: "Filed" };
    } finally {
      await release();
    }
  }

  private async perform(c: Contract, step: StepName, faults: Faults): Promise<{ ref?: string; log: string }> {
    if (step === "convention") return { ref: `CONV-${c.bodyHash.slice(0, 8)}`, log: "convention: generated from the contract data" };
    if (step === "billing") {
      let i = 0;
      for (const amountCents of instalments(c.amountCents)) {
        const n = ++i;
        await this.store.invoices.updateOne(
          { _id: `${c._id}-${n}` },
          { $setOnInsert: { visitor: c.visitor, contractId: c._id, cfaRef: c.cfaRef, n, amountCents, createdAt: new Date() } },
          { upsert: true },
        );
      }
      return { log: "billing: 3 instalments scheduled" };
    }
    const partner = step === "signature" ? this.signature() : this.funder();
    const held = await partner.find(c.visitor, c._id);
    const rec = held ?? await partner.create(c.visitor, c._id, c.cfaRef, faults);
    if (step === "funding" && faults.take("crash-after-funder")) throw new ProcessCrashed("the process stopped before saving");
    return { ref: rec._id, log: held ? `${step}: partner already held ${rec._id}, reused` : `${step}: created ${rec._id}` };
  }

  private async mark(id: string, step: StepName, state: "doing" | "done" | "failed", request: string, event: string, ref?: string, note?: string) {
    const at = new Date();
    await this.store.contracts.updateOne({ _id: id }, {
      $set: { [`steps.${step}`]: { state, at, ...(ref ? { ref } : {}), ...(note ? { note } : {}) }, status: "filing" },
      $push: { log: { at, request, event } },
    });
  }
}
