import { SendMessageCommand, SQSClient } from "@aws-sdk/client-sqs";
import { runVerification } from "./agent.js";
import type { Db } from "./db.js";
import type { ModelDeps } from "./model.js";

export type Queue = { kind: string; publish(id: number, delayMs?: number): Promise<void>; drain(): Promise<void> };

/** Default: the verification table is the queue. Used by the hosted demo. */
export function localQueue(db: Db, deps: ModelDeps = {}): Queue {
  let chain: Promise<void> = Promise.resolve();
  const q: Queue = {
    kind: "PostgreSQL work queue",
    async publish(id, delayMs = 0) {
      const run = () => {
        chain = chain.then(async () => {
          const out = await runVerification(db, id, deps, Date.now() + 5);
          if (out.status === "retry") await q.publish(id, out.retryInMs);
        }).catch((e) => console.error("verification failed", id, e));
      };
      if (delayMs) setTimeout(run, delayMs).unref();
      else run();
    },
    drain: () => chain,
  };
  return q;
}

/** On AWS: SQS carries the id, src/lambda.ts consumes it (infra/template.yaml). */
export function sqsQueue(queueUrl: string, client: Pick<SQSClient, "send"> = new SQSClient({})): Queue {
  return {
    kind: "Amazon SQS",
    async publish(id, delayMs = 0) {
      await client.send(new SendMessageCommand({ QueueUrl: queueUrl, MessageBody: JSON.stringify({ id }), DelaySeconds: Math.min(900, Math.ceil(delayMs / 1000)) }));
    },
    drain: async () => {},
  };
}
