import { idempotencyKeys, queue, schedules, task } from "@trigger.dev/sdk";
import { type Db, connect, tx } from "../pipeline/db.ts";
import { STEPS, type Step, asksWriter, firstSteps, stepKey } from "../pipeline/steps.ts";
import { children } from "../pipeline/stored.ts";
import { WriterRefused, httpWriter } from "../pipeline/writer.ts";

/**
 * Not deployed here. These tasks call the same step functions as the small worker in src/run/worker.ts. The job service
 * takes the place of the step table: its idempotency keys are our step keys, its delays hold back the reserve lessons.
 */
let pool: Db | undefined;
const db = () => (pool ??= connect(process.env.DATABASE_URL, 5));

/** A payload is stored as JSON, so its times are texts. */
type Payload = Omit<Step, "dueAt" | "notBefore"> & { night: string; dueAt: string; notBefore: string | null };

const writerQueue = queue({ name: "writer", concurrencyLimit: 4 });
const proofQueue = queue({ name: "proof", concurrencyLimit: 20 });

export const lessonStep = task({
  id: "lesson-step",
  queue: proofQueue,
  retry: { maxAttempts: 30 },
  catchError: async ({ error }) => (error instanceof WriterRefused ? { retryAt: new Date(Date.now() + 20 * 60_000) } : undefined),
  run: async (payload: Payload) => {
    const step: Step = { ...payload, dueAt: new Date(payload.dueAt), notBefore: null };
    const out = await STEPS[step.name]({ db: db(), writer: httpWriter(process.env.WRITER_URL ?? "") }, step);
    const next = await tx(db(), out.store);
    // Outside the transaction: when this fails, the retry repeats the step and the global keys keep the next steps single.
    for (const n of next) await send(n, payload.night);
    return { next: next.map(stepKey), tokens: out.tokens };
  },
});

async function send(s: Step, night: string) {
  const payload: Payload = { night, name: s.name, subject: s.subject, input: s.input, dueAt: s.dueAt.toISOString(), notBefore: s.notBefore?.toISOString() ?? null };
  await lessonStep.trigger(payload, {
    idempotencyKey: await idempotencyKeys.create([night, stepKey(s)], { scope: "global" }),
    queue: asksWriter(s.name) ? writerQueue.name : proofQueue.name,
    ...(s.notBefore ? { delay: s.notBefore } : {}),
    // seconds of head start in the queue: the sooner the child starts, the more
    priority: Math.max(0, Math.round((Date.now() + 86_400_000 - s.dueAt.getTime()) / 1000)),
    tags: [s.subject],
  });
}

/** Every night at 4:00: write each core once, and hold one reserve step per child until 30 minutes before the start. */
export const prepareLessons = schedules.task({
  id: "prepare-lessons",
  cron: { pattern: "0 4 * * *", timezone: "America/New_York" },
  run: async (payload) => {
    const lessons = (await db().query("select l.id, l.due_at, c.core from lesson l join child c on c.id = l.child_id where l.status <> 'published'")).rows;
    const steps = firstSteps(lessons, children());
    for (const s of steps) await send(s, payload.timestamp.toISOString().slice(0, 10));
    return { steps: steps.length };
  },
});
