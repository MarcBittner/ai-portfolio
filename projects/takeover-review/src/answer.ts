import { PGlite } from "@electric-sql/pglite";
import { review } from "./core/review.ts";
import { type Message, START } from "./supervise.ts";
import type { Job } from "./core/types.ts";
import { extensions } from "./extensions.ts";

/** What a worker does with a job, in the browser and in Node. */
export async function answer(job: Job, post: (message: Message) => void): Promise<void> {
  try {
    post({ type: "stage", label: START });
    const db = await PGlite.create({ extensions });
    post({ type: "done", result: await review(job, db, post) });
  } catch (error) {
    post({ type: "error", message: error instanceof Error ? error.message : String(error) });
  }
}
