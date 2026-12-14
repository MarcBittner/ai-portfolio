import { Queue, Worker } from "bullmq";
import { translate } from "./mt.ts";
import { LANGS, validate, type Lang } from "./phrases.ts";
import { allPhrases, getFaults, getTr, pushFeed, redis, setTr } from "./store.ts";

export const NAME = "translate";
export const ATTEMPTS = 3;
export type JobData = { id: string; text: string; lang: Lang; batch: string };

export const queue = new Queue<JobData>(NAME, { connection: redis });

export const worker = new Worker<JobData>(
  NAME,
  async (job) => {
    const { id, text, lang } = job.data;
    const out = await translate(text, lang, job.attemptsMade, await getFaults());
    const v = validate(text, out.text);
    if (!v.ok) throw new Error(`rejected by validator: ${v.reason}`);
    await setTr(lang, id, { text: out.text, provider: out.provider, status: "done", attempts: job.attemptsMade + 1 });
  },
  { connection: redis, concurrency: 2 },
);

worker.on("failed", async (job, err) => {
  if (!job || job.attemptsMade < (job.opts.attempts ?? 1)) return;
  const { id, lang } = job.data;
  await setTr(lang, id, { text: "", provider: "none", status: "failed", attempts: job.attemptsMade, error: err.message });
  await pushFeed(`#localization: "${job.data.text}" failed after ${job.attemptsMade} tries (${LANGS[lang]}): ${err.message}`);
});

worker.on("completed", async (job) => {
  const left = await redis.decr(`batch:${job.data.batch}`);
  if (left === 0) await pushFeed(`#localization: ${LANGS[job.data.lang]} batch finished`);
});

/** Queue one job per phrase that has no usable translation; the job id makes a double click a no-op. */
export async function enqueue(lang: Lang) {
  const todo: { id: string; text: string }[] = [];
  for (const p of await allPhrases()) {
    const t = await getTr(lang, p.id);
    if (!t || t.status === "failed") todo.push(p);
  }
  if (!todo.length) return { queued: 0 };
  const batch = `${lang}-${Date.now()}`;
  await redis.set(`batch:${batch}`, todo.length, "EX", 600);
  const stamp = Date.now();
  await queue.addBulk(
    todo.map((p) => ({
      name: "translate",
      data: { id: p.id, text: p.text, lang, batch },
      opts: { jobId: `${lang}-${p.id}-${stamp}`, attempts: ATTEMPTS, backoff: { type: "exponential", delay: 400 }, removeOnComplete: 200, removeOnFail: 200 },
    })),
  );
  await pushFeed(`#localization: ${todo.length} phrases queued for ${LANGS[lang]}`);
  return { queued: todo.length };
}

export async function counts() {
  return queue.getJobCounts("waiting", "active", "delayed", "completed", "failed");
}

export async function reset() {
  await queue.obliterate({ force: true });
  await redis.flushdb();
}
