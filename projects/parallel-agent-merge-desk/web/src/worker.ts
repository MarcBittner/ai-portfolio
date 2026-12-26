// The server sends this file with a policy of its own: it may evaluate code and may not open any connection.
import { survey, tryReply } from "./engine.ts";
import type { Reply, Workspace } from "./types.ts";

export type Job = { kind: "survey"; ws: Workspace } | { kind: "reply"; ws: Workspace; id: string; reply: Reply; going: number; named: number[] };

self.onmessage = (e: MessageEvent<Job>) => {
  const job = e.data;
  try {
    const result = job.kind === "survey"
      ? survey(job.ws, (done, all, mask) => self.postMessage({ progress: { done, all, mask } }))
      : tryReply(job.ws, job.id, job.reply, job.going, job.named);
    self.postMessage({ result });
  } catch (err) {
    self.postMessage({ error: String(err instanceof Error ? err.message : err).slice(0, 300) });
  }
};
