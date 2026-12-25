import { Injectable, OnModuleDestroy, OnModuleInit } from "@nestjs/common";
import { randomUUID } from "node:crypto";
import Redis from "ioredis";
import { Collection, MongoClient } from "mongodb";
import { Contract } from "./domain";

export interface PartnerRecord { _id: string; visitor: string; externalRef: string; cfaRef: string; createdAt: Date }
export interface Invoice { _id: string; visitor: string; contractId: string; cfaRef: string; n: number; amountCents: number; createdAt: Date }

const KEEP_SECONDS = 6 * 3600;
const RELEASE = `if redis.call("get", KEYS[1]) == ARGV[1] then return redis.call("del", KEYS[1]) end return 0`;

@Injectable()
export class Store implements OnModuleInit, OnModuleDestroy {
  private client = new MongoClient(process.env.MONGO_URL ?? "mongodb://127.0.0.1:27017/filing");
  readonly redis = new Redis(process.env.REDIS_URL ?? "redis://127.0.0.1:6379/0");
  contracts!: Collection<Contract>;
  envelopes!: Collection<PartnerRecord>;
  funderFiles!: Collection<PartnerRecord>;
  invoices!: Collection<Invoice>;

  async onModuleInit() {
    await this.client.connect();
    const db = this.client.db();
    this.contracts = db.collection("contracts");
    this.envelopes = db.collection("partner_envelopes");
    this.funderFiles = db.collection("partner_funder_files");
    this.invoices = db.collection("invoices");
    await this.contracts.createIndex(
      { visitor: 1, intakeKey: 1 },
      { unique: true, partialFilterExpression: { intakeKey: { $type: "string" } } },
    );
    for (const c of [this.contracts, this.envelopes, this.funderFiles, this.invoices] as Collection<any>[]) {
      await c.createIndex({ createdAt: 1 }, { expireAfterSeconds: KEEP_SECONDS });
      await c.createIndex({ visitor: 1 });
    }
  }

  async onModuleDestroy() {
    await this.client.close();
    this.redis.disconnect();
  }

  async ping() {
    await this.client.db().command({ ping: 1 });
    await this.redis.ping();
  }

  /** One worker per contract. The expiry frees a lock whose owner died. */
  async lock(name: string): Promise<(() => Promise<void>) | null> {
    const token = randomUUID();
    const ok = await this.redis.set(`lock:${name}`, token, "PX", 10_000, "NX");
    if (!ok) return null;
    return async () => { await this.redis.eval(RELEASE, 1, `lock:${name}`, token); };
  }

  async clear(visitor: string) {
    for (const c of [this.contracts, this.envelopes, this.funderFiles, this.invoices] as Collection<any>[]) {
      await c.deleteMany({ visitor });
    }
    await this.redis.del(`seeded:${visitor}`);
  }
}
