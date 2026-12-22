import { setTimeout as sleep } from 'node:timers/promises';
import { MongoBulkWriteError } from 'mongodb';
import { InvalidSbom, parseSbom } from './sbom.js';
import { claim, fail, type Job, type Store } from './store.js';

const KEEP_LOAD_JOBS = 1500;

export async function handle(store: Store, job: Job): Promise<'done' | 'failed' | 'abandoned'> {
  // A large SBOM can outlast the lease, so a live worker keeps renewing it.
  const heartbeat = setInterval(() => {
    void store.jobs.updateOne({ _id: job._id, owner: job.owner, state: 'processing' }, { $set: { leaseUntil: new Date(Date.now() + store.options.leaseMs) } }).catch(console.error);
  }, store.options.leaseMs / 3);
  try {
    const t0 = performance.now();
    const sbom = parseSbom(job.raw);
    const t1 = performance.now();
    const docs = sbom.components.map((c) => ({ ...c, product: sbom.product, jobId: job._id }));
    const write = async (part: typeof docs) => {
      if (!part.length) return;
      try {
        await store.components.insertMany(part.map((d) => ({ ...d })), { ordered: false });
      } catch (err) {
        if (!(err instanceof MongoBulkWriteError) || err.code !== 11000) throw err;
        // An earlier attempt left rows behind: overwrite on (jobId, ref).
        await store.components.bulkWrite(
          part.map((doc) => ({ replaceOne: { filter: { jobId: doc.jobId, ref: doc.ref }, replacement: doc, upsert: true } })),
          { ordered: false },
        );
      }
    };
    if (job.fault === 'crash' && job.attempts === 1) {
      await write(docs.slice(0, Math.ceil(docs.length / 2)));
      await store.jobs.updateOne({ _id: job._id }, { $push: { history: `${job.owner} stopped after writing half the components` } });
      return 'abandoned';
    }
    if (job.fault === 'db-errors') throw new Error('database write refused (simulated)');
    await write(docs);
    await publish(store, job, sbom);
    const writeMs = performance.now() - t1;
    await store.jobs.updateOne(
      { _id: job._id, owner: job.owner },
      {
        $set: { state: 'done', raw: '', error: '', leaseUntil: null, finishedAt: new Date(), components: docs.length, parseMs: t1 - t0, writeMs },
        $push: { history: `published ${sbom.product} ${sbom.version}: ${docs.length} components` },
      },
    );
    return 'done';
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    await fail(store, job, message, !(err instanceof InvalidSbom));
    return 'failed';
  } finally {
    clearInterval(heartbeat);
  }
}

async function publish(store: Store, job: Job, sbom: ReturnType<typeof parseSbom>): Promise<void> {
  const next = {
    version: sbom.version,
    format: sbom.format,
    jobId: job._id,
    seq: job._id,
    rootRef: sbom.rootRef,
    edges: Object.entries(sbom.edges),
    componentCount: sbom.components.length,
    synthetic: job.label === 'load test',
    publishedAt: new Date(),
  };
  // Only a later upload may replace the current one, whatever order the workers finish in.
  await store.products.updateOne({ _id: sbom.product }, { $setOnInsert: next }, { upsert: true });
  await store.products.updateOne({ _id: sbom.product, seq: { $lt: job._id } }, { $set: next });
  const current = await store.products.findOne({ _id: sbom.product }, { projection: { jobId: 1 } });
  await store.components.deleteMany({ product: sbom.product, jobId: { $lt: current!.jobId } });
}

export async function prune(store: Store): Promise<void> {
  const old = await store.jobs.find({ label: 'load test', state: 'done' }, { projection: { _id: 1 } }).sort({ _id: -1 }).skip(KEEP_LOAD_JOBS).toArray();
  if (old.length) await store.jobs.deleteMany({ _id: { $in: old.map((j) => j._id) } });
}

export async function runOnce(store: Store, owner: string): Promise<boolean> {
  const job = await claim(store, owner);
  if (!job) return false;
  await handle(store, job);
  return true;
}

export function startWorkers(store: Store, count: number) {
  let stopping = false;
  const loops = Array.from({ length: count }, async (_, i) => {
    const owner = `worker-${i + 1}`;
    while (!stopping) {
      try {
        if (!(await runOnce(store, owner))) await sleep(100);
      } catch (err) {
        console.error(owner, err);
        await sleep(1000);
      }
    }
  });
  const pruner = setInterval(() => void prune(store).catch(console.error), 5000);
  return async () => {
    stopping = true;
    clearInterval(pruner);
    await Promise.all(loops);
  };
}
