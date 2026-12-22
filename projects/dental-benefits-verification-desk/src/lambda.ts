import type { SQSBatchResponse, SQSEvent } from "aws-lambda";
import { runVerification } from "./agent.js";
import { openDb, type Db } from "./db.js";
import { sqsQueue, type Queue } from "./queue.js";

export async function consume(event: SQSEvent, db: Db, queue: Queue): Promise<SQSBatchResponse> {
  const batchItemFailures: SQSBatchResponse["batchItemFailures"] = [];
  for (const record of event.Records) {
    try {
      const { id } = JSON.parse(record.body) as { id: number };
      if (!Number.isInteger(id)) throw new Error("message has no verification id");
      const out = await runVerification(db, id);
      if (out.status === "retry") await queue.publish(id, out.retryInMs);
    } catch (e) {
      console.error("record failed", record.messageId, e);
      batchItemFailures.push({ itemIdentifier: record.messageId });
    }
  }
  return { batchItemFailures };
}

let shared: Promise<Db> | undefined;

export async function handler(event: SQSEvent) {
  if (!process.env.DATABASE_URL || !process.env.SQS_QUEUE_URL) throw new Error("DATABASE_URL and SQS_QUEUE_URL are required");
  shared ??= openDb();
  return consume(event, await shared, sqsQueue(process.env.SQS_QUEUE_URL));
}
