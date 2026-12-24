import { randomUUID } from "node:crypto";
import { Collection } from "mongodb";
import { Fault } from "./domain";
import { PartnerRecord } from "./store";

export class PartnerTimeout extends Error {}
export class PartnerRefused extends Error {}
export class ProcessCrashed extends Error {}

/** One injected fault, used up by the first call it applies to. */
export class Faults {
  private used = false;
  constructor(private readonly fault: Fault) {}
  take(f: Fault) {
    if (this.used || f !== this.fault) return false;
    this.used = true;
    return true;
  }
}

/**
 * Stand-ins for an e-signature service and a funder (OPCO). Like many real APIs they create a new
 * record on every call, but can be asked what they already hold for our reference.
 */
export class Partner {
  constructor(
    private readonly records: Collection<PartnerRecord>,
    private readonly prefix: string,
    private readonly lostReply: Fault | null,
    private readonly refusal: Fault | null,
  ) {}

  async find(visitor: string, externalRef: string) {
    return this.records.findOne({ visitor, externalRef });
  }

  async create(visitor: string, externalRef: string, cfaRef: string, faults: Faults) {
    if (this.refusal && faults.take(this.refusal)) throw new PartnerRefused("503 from the funder, nothing was created");
    const rec = { _id: `${this.prefix}-${randomUUID().slice(0, 8)}`, visitor, externalRef, cfaRef, createdAt: new Date() };
    await this.records.insertOne(rec);
    if (this.lostReply && faults.take(this.lostReply)) throw new PartnerTimeout("no reply within 10 s, the request may have gone through");
    return rec;
  }
}
