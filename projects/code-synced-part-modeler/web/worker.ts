import { run } from "../src/lang";
import type { Job, Reply } from "../src/sync";

// Stands in for a remote modeling engine: replies take as long as the caller says, so they can arrive out of order.
self.onmessage = (e: MessageEvent<Job & { delay: number }>) => {
  const { file, revision, source, delay } = e.data;
  const reply: Reply = { file, revision, result: run(source) };
  setTimeout(() => self.postMessage(reply), delay);
};
