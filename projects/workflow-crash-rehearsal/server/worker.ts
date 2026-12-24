import { Engine } from "./engine.js";
import { Journal } from "./journal.js";
import type { Job } from "./types.js";

let journal: Journal | undefined;
let file = "";

process.on("message", async (job: Job) => {
  if (file !== job.db) {
    journal?.close();
    journal = new Journal(job.db);
    file = job.db;
  }
  const finish = await new Engine(job, journal!).run();
  if (finish.state !== "asks" || !job.decision || job.resumed) journal!.forget(job.run);
  process.send!({ run: job.run, finish });
});
process.on("disconnect", () => process.exit(0));
process.send!({ ready: true });
