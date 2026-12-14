import { and, desc, eq, sql } from "drizzle-orm";
import { etag, renderStem, STEMS, toWav, type Stem } from "./audio.ts";
import { price, type Kind } from "./cost.ts";
import { deliveries, jobs, ledger, steps, tracks, type Db } from "./db.ts";

export type Op = "separate" | "preview";
export const stemsFor = (op: Op): readonly Stem[] => (op === "separate" ? STEMS : ["drums"]);

export type Blob = { data: Uint8Array<ArrayBuffer>; etag: string };
export const blobs = new Map<string, Blob>();
export const blobKey = (trackId: string, stem: string) => `${trackId}/${stem}`;

const MAX_ATTEMPTS = 3;
const STEP_ORDER = ["enqueue", "infer", "store", "publish"] as const;
type Step = (typeof STEP_ORDER)[number];

export class GpuWorkerLost extends Error {}

export async function submit(db: Db, input: { trackId: string; op: Op; idemKey: string; flaky: boolean }) {
  const [track] = await db.select().from(tracks).where(eq(tracks.id, input.trackId));
  if (!track) throw new Error("unknown track");
  const inserted = await db.insert(jobs)
    .values({ idemKey: input.idemKey, trackId: input.trackId, op: input.op, flaky: input.flaky ? 1 : 0 })
    .onConflictDoNothing({ target: jobs.idemKey }).returning();
  if (inserted[0]) return { job: inserted[0], replayed: false };
  const [existing] = await db.select().from(jobs).where(eq(jobs.idemKey, input.idemKey));
  return { job: existing, replayed: true };
}

async function runStep(db: Db, jobId: number, name: Step, attempt: number, fn: () => Promise<{ charges: [Kind, number, string][] }>) {
  const done = await db.select().from(steps).where(and(eq(steps.jobId, jobId), eq(steps.name, name)));
  if (done.length) return;
  const t0 = performance.now();
  const { charges } = await fn();
  await db.transaction(async (tx) => {
    await tx.insert(steps).values({ jobId, name, attempt, ms: Math.round(performance.now() - t0) }).onConflictDoNothing();
    for (const [kind, units, ref] of charges) {
      await tx.insert(ledger).values({ jobId, kind, ref, units, microUsd: price(kind, units) }).onConflictDoNothing();
    }
  });
}

export async function runJob(db: Db, jobId: number, opts: { pauseMs?: number } = {}) {
  const pause = () => new Promise((r) => setTimeout(r, opts.pauseMs ?? 0));
  const [job] = await db.select().from(jobs).where(eq(jobs.id, jobId));
  const [track] = await db.select().from(tracks).where(eq(tracks.id, job.trackId));
  const stems = stemsFor(job.op as Op);

  for (let attempt = job.attempts + 1; attempt <= MAX_ATTEMPTS; attempt++) {
    await db.update(jobs).set({ status: "running", attempts: attempt }).where(eq(jobs.id, jobId));
    try {
      await runStep(db, jobId, "enqueue", attempt, async () => (await pause(), { charges: [["queue", 2, "send+ack"]] }));
      await runStep(db, jobId, "infer", attempt, async () => {
        await pause();
        const gpuSeconds = Math.ceil(stems.length * track.seconds * 0.25);
        if (job.flaky && attempt === 1) {
          await db.insert(ledger).values({ jobId, kind: "gpu", ref: "lost-attempt-1", units: 1, microUsd: price("gpu", 1) }).onConflictDoNothing();
          throw new GpuWorkerLost("GPU worker lost mid-inference");
        }
        for (const stem of stems) {
          const data = toWav(renderStem(stem, track.bpm, track.seconds, track.root));
          blobs.set(blobKey(track.id, stem), { data, etag: await etag(data) });
        }
        return { charges: [["gpu", gpuSeconds, `attempt-${attempt}`]] };
      });
      await runStep(db, jobId, "store", attempt, async () => (await pause(), { charges: [["r2_put", stems.length, "stems"]] }));
      await runStep(db, jobId, "publish", attempt, async () => (await pause(), { charges: [["queue", 1, "publish"]] }));
      await db.update(jobs).set({ status: "done" }).where(eq(jobs.id, jobId));
      return;
    } catch (e) {
      if (!(e instanceof GpuWorkerLost)) throw e;
      await db.update(jobs).set({ status: attempt < MAX_ATTEMPTS ? "retrying" : "failed" }).where(eq(jobs.id, jobId));
      await new Promise((r) => setTimeout(r, (opts.pauseMs ?? 0) * attempt));
    }
  }
}

export async function recordDelivery(db: Db, trackId: string, stem: string, bytes: number) {
  await db.insert(deliveries).values({ trackId, stem, gets: 1, bytes })
    .onConflictDoUpdate({ target: [deliveries.trackId, deliveries.stem], set: { gets: sql`${deliveries.gets} + 1`, bytes: sql`${deliveries.bytes} + ${bytes}` } });
}

export async function jobView(db: Db, jobId: number) {
  const [job] = await db.select().from(jobs).where(eq(jobs.id, jobId));
  if (!job) return null;
  const done = await db.select().from(steps).where(eq(steps.jobId, jobId));
  const lines = await db.select().from(ledger).where(eq(ledger.jobId, jobId)).orderBy(ledger.id);
  return {
    id: job.id, track: job.trackId, op: job.op, status: job.status, attempts: job.attempts,
    steps: STEP_ORDER.map((name) => ({ name, done: done.some((s) => s.name === name), ms: done.find((s) => s.name === name)?.ms ?? null })),
    ledger: lines.map((l) => ({ kind: l.kind, ref: l.ref, units: l.units, microUsd: l.microUsd })),
    totalMicroUsd: lines.reduce((a, l) => a + l.microUsd, 0),
  };
}

export async function recentJobs(db: Db) {
  const rows = await db.select({ id: jobs.id }).from(jobs).orderBy(desc(jobs.id)).limit(8);
  return (await Promise.all(rows.map((r) => jobView(db, r.id)))).filter((j) => j !== null);
}

export async function costSummary(db: Db) {
  const byKind = await db.select({ kind: ledger.kind, units: sql<number>`sum(${ledger.units})::int`, microUsd: sql<number>`sum(${ledger.microUsd})::int` })
    .from(ledger).groupBy(ledger.kind).orderBy(ledger.kind);
  const [d] = await db.select({ gets: sql<number>`coalesce(sum(${deliveries.gets}),0)::int`, bytes: sql<number>`coalesce(sum(${deliveries.bytes}),0)::int` }).from(deliveries);
  const delivery = { gets: d.gets, bytes: d.bytes, microUsd: price("r2_get", d.gets) + price("egress", d.bytes) };
  const [c] = await db.select({ n: sql<number>`count(*) filter (where status = 'done')::int` }).from(jobs);
  const pipelineMicro = byKind.reduce((a, r) => a + r.microUsd, 0);
  const total = pipelineMicro + delivery.microUsd;
  return { byKind, delivery, completedJobs: c.n, totalMicroUsd: total, perCompletedJobMicroUsd: c.n ? Math.round(total / c.n) : null };
}
