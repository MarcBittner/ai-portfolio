import { MongoClient } from "mongodb";
import type { Collection as MCollection, Document } from "mongodb";
import type { Collection, Explain, Filter, FindOptions, Store } from "./store.ts";
import type { AuditEvent, Certificate } from "./types.ts";

class MongoCollection<T extends { _id: string }> implements Collection<T> {
  private c: MCollection<Document>;
  constructor(c: MCollection<Document>) {
    this.c = c;
  }
  async insertMany(docs: T[]) {
    for (let i = 0; i < docs.length; i += 5000) await this.c.insertMany(docs.slice(i, i + 5000) as Document[]);
  }
  async insertOne(doc: T) {
    await this.c.insertOne(doc as Document);
  }
  async updateOne(id: string, set: Partial<T>) {
    const r = await this.c.updateOne({ _id: id } as Document, { $set: set as Document });
    return r.matchedCount === 1;
  }
  async find(filter: Filter, opts: FindOptions = {}) {
    let cur = this.c.find(filter);
    if (opts.sort) cur = cur.sort(opts.sort);
    if (opts.skip) cur = cur.skip(opts.skip);
    if (opts.limit !== undefined) cur = cur.limit(opts.limit);
    return (await cur.toArray()) as unknown as T[];
  }
  async count(filter: Filter) {
    return this.c.countDocuments(filter);
  }
  async groupCount(filter: Filter, by: string) {
    const rows = await this.c.aggregate<{ _id: unknown; n: number }>([{ $match: filter }, { $group: { _id: `$${by}`, n: { $sum: 1 } } }]).toArray();
    return Object.fromEntries(rows.map((r) => [String(r._id), r.n]));
  }
  async explain(filter: Filter, opts: FindOptions = {}, forceScan = false): Promise<Explain> {
    let cur = this.c.find(filter);
    if (forceScan) cur = cur.hint({ $natural: 1 });
    if (opts.sort) cur = cur.sort(opts.sort);
    if (opts.limit !== undefined) cur = cur.limit(opts.limit);
    const e = (await cur.explain("executionStats")) as { executionStats: { totalDocsExamined: number; nReturned: number; executionTimeMillis: number }; queryPlanner: { winningPlan: Document } };
    const plan = JSON.stringify(e.queryPlanner.winningPlan);
    const idx = /"indexName":"([^"]+)"/.exec(plan);
    return { docsExamined: e.executionStats.totalDocsExamined, docsReturned: e.executionStats.nReturned, index: idx ? idx[1] : null, ms: e.executionStats.executionTimeMillis };
  }
  async createIndex(keys: string[]) {
    await this.c.createIndex(Object.fromEntries(keys.map((k) => [k, 1])));
  }
}

export async function mongoStore(url: string, dbName: string): Promise<Store> {
  const client = new MongoClient(url, { serverSelectionTimeoutMS: 5000 });
  await client.connect();
  const db = client.db(dbName);
  await db.dropDatabase();
  return {
    kind: "mongodb",
    certificates: new MongoCollection<Certificate>(db.collection("certificates")),
    audit: new MongoCollection<AuditEvent>(db.collection("audit")),
    async close() {
      await client.close();
    },
  };
}
