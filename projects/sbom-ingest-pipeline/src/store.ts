import { createHash } from 'node:crypto';
import { MongoClient, MongoServerError, ObjectId, type Collection, type Db } from 'mongodb';
import type { Component, Sbom } from './sbom.js';

export type Fault = '' | 'crash' | 'db-errors';

export type Job = {
  _id: ObjectId;
  hash: string;
  raw: string;
  label: string;
  state: 'queued' | 'processing' | 'done' | 'dead';
  attempts: number;
  notBefore: Date;
  leaseUntil: Date | null;
  owner: string;
  fault: Fault;
  error: string;
  history: string[];
  createdAt: Date;
  finishedAt: Date | null;
  components: number;
  parseMs: number;
  writeMs: number;
  batch: string;
};

export type ComponentDoc = Component & { product: string; jobId: ObjectId };

export type ProductDoc = {
  _id: string;
  version: string;
  format: Sbom['format'];
  jobId: ObjectId;
  seq: ObjectId;
  rootRef: string;
  edges: [string, string[]][];
  componentCount: number;
  synthetic: boolean;
  publishedAt: Date;
};

export type Advisory = {
  _id: string;
  component: string;
  fixedIn: string;
  severity: 'critical' | 'high' | 'medium';
  summary: string;
  publishedAt: Date;
};

export type Options = { leaseMs: number; retryMs: number; maxAttempts: number; queueLimit: number };

export const DEFAULTS: Options = { leaseMs: 4000, retryMs: 700, maxAttempts: 3, queueLimit: 200 };

export class QueueFull extends Error {}

export type Store = {
  client: MongoClient;
  db: Db;
  jobs: Collection<Job>;
  components: Collection<ComponentDoc>;
  products: Collection<ProductDoc>;
  advisories: Collection<Advisory>;
  options: Options;
};

export async function connect(url: string, dbName: string, options: Partial<Options> = {}): Promise<Store> {
  const client = new MongoClient(url, { serverSelectionTimeoutMS: 30_000, maxPoolSize: 10 });
  await client.connect();
  const db = client.db(dbName);
  const store: Store = {
    client,
    db,
    jobs: db.collection<Job>('jobs'),
    components: db.collection<ComponentDoc>('components'),
    products: db.collection<ProductDoc>('products'),
    advisories: db.collection<Advisory>('advisories'),
    options: { ...DEFAULTS, ...options },
  };
  await createIndexes(store);
  return store;
}

export async function createIndexes(store: Store): Promise<void> {
  await Promise.all([
    store.jobs.createIndex({ hash: 1 }, { unique: true }),
    store.jobs.createIndex({ state: 1, notBefore: 1, _id: 1 }),
    store.jobs.createIndex({ state: 1, leaseUntil: 1 }),
    store.components.createIndex({ jobId: 1, ref: 1 }, { unique: true }),
    store.components.createIndex({ name: 1 }),
  ]);
}

export async function enqueue(store: Store, raw: string, extra: { label?: string; fault?: Fault; batch?: string } = {}) {
  const hash = createHash('sha256').update(raw).digest('hex');
  const seen = await store.jobs.findOne({ hash }, { projection: { state: 1 } });
  if (seen) return { id: seen._id, duplicate: true };
  const waiting = await store.jobs.countDocuments({ state: { $in: ['queued', 'processing'] } });
  if (waiting >= store.options.queueLimit) throw new QueueFull(`queue holds ${waiting} jobs`);
  const id = new ObjectId();
  try {
    await store.jobs.insertOne({
      _id: id,
      hash,
      raw,
      label: extra.label ?? 'upload',
      state: 'queued',
      attempts: 0,
      notBefore: new Date(),
      leaseUntil: null,
      owner: '',
      fault: extra.fault ?? '',
      error: '',
      history: ['queued'],
      createdAt: new Date(),
      finishedAt: null,
      components: 0,
      parseMs: 0,
      writeMs: 0,
      batch: extra.batch ?? '',
    });
  } catch (err) {
    if (err instanceof MongoServerError && err.code === 11000) {
      const first = await store.jobs.findOne({ hash }, { projection: { _id: 1 } });
      return { id: first!._id, duplicate: true };
    }
    throw err;
  }
  return { id, duplicate: false };
}

/** Takes the oldest runnable job, or one whose worker stopped renewing its lease. One atomic update, so two workers never get the same job. */
export function claim(store: Store, owner: string, now = new Date()) {
  return store.jobs.findOneAndUpdate(
    {
      $or: [
        { state: 'queued', notBefore: { $lte: now } },
        { state: 'processing', leaseUntil: { $lt: now } },
      ],
    },
    [
      {
        $set: {
          history: {
            $concatArrays: [
              '$history',
              { $cond: [{ $eq: ['$state', 'processing'] }, [{ $concat: ['lease expired, taken over by ', owner] }], [{ $concat: ['claimed by ', owner] }]] },
            ],
          },
          state: 'processing',
          owner,
          leaseUntil: new Date(now.getTime() + store.options.leaseMs),
          attempts: { $add: ['$attempts', 1] },
        },
      },
    ],
    { sort: { _id: 1 }, returnDocument: 'after' },
  );
}

export async function fail(store: Store, job: Job, message: string, retry: boolean): Promise<void> {
  const again = retry && job.attempts < store.options.maxAttempts;
  const wait = store.options.retryMs * 2 ** (job.attempts - 1);
  await store.jobs.updateOne(
    { _id: job._id, owner: job.owner, state: 'processing' },
    {
      $set: {
        state: again ? 'queued' : 'dead',
        error: message,
        leaseUntil: null,
        notBefore: new Date(Date.now() + (again ? wait : 0)),
        finishedAt: again ? null : new Date(),
      },
      $push: { history: again ? `attempt ${job.attempts} failed: ${message}; retry in ${wait} ms` : `moved to dead letter: ${message}` },
    },
  );
}

export async function replay(store: Store, id: ObjectId): Promise<boolean> {
  const done = await store.jobs.updateOne(
    { _id: id, state: 'dead' },
    { $set: { state: 'queued', attempts: 0, fault: '', error: '', notBefore: new Date(), finishedAt: null }, $push: { history: 'replayed by hand' } },
  );
  return done.modifiedCount === 1;
}
