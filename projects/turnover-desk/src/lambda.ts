import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import { DynamoDBDocumentClient, GetCommand, PutCommand } from "@aws-sdk/lib-dynamodb";
import { SendMessageCommand, SQSClient } from "@aws-sdk/client-sqs";
import type { Message, WorkOrder } from "./domain.ts";
import { BadRequest, ingest, type Store, triage } from "./handlers.ts";
import { gatewayChat } from "./model.ts";

const db = DynamoDBDocumentClient.from(new DynamoDBClient({}));
const sqs = new SQSClient({});

const store: Store = {
  async get(id) {
    const r = await db.send(new GetCommand({ TableName: process.env.TABLE, Key: { id } }));
    return r.Item as WorkOrder | undefined;
  },
  async putIfNew(order) {
    try {
      await db.send(new PutCommand({ TableName: process.env.TABLE, Item: order, ConditionExpression: "attribute_not_exists(id)" }));
      return true;
    } catch (e) {
      if ((e as Error).name === "ConditionalCheckFailedException") return false;
      throw e;
    }
  },
};

export async function api(event: { body?: string }) {
  try {
    const m = await ingest(JSON.parse(event.body ?? "{}"), {
      send: async (msg) => void (await sqs.send(new SendMessageCommand({ QueueUrl: process.env.QUEUE_URL, MessageBody: JSON.stringify(msg) }))),
    });
    return { statusCode: 202, body: JSON.stringify({ queued: m.id }) };
  } catch (e) {
    if (e instanceof BadRequest || e instanceof SyntaxError) return { statusCode: 400, body: JSON.stringify({ error: e.message }) };
    throw e;
  }
}

type SqsEvent = { Records: { messageId: string; body: string; attributes: { ApproximateReceiveCount: string } }[] };

export async function worker(event: SqsEvent) {
  const batchItemFailures: { itemIdentifier: string }[] = [];
  for (const r of event.Records) {
    try {
      const m = JSON.parse(r.body) as Message;
      const { order, duplicate } = await triage(m, { store, chat: gatewayChat, visitor: m.homeId }, Number(r.attributes.ApproximateReceiveCount));
      console.log(JSON.stringify({ event: "triaged", id: m.id, urgency: order.urgency, rules: order.source === "keyword rules", duplicate }));
    } catch (e) {
      console.error(JSON.stringify({ event: "triage_failed", id: r.messageId, error: (e as Error).message }));
      batchItemFailures.push({ itemIdentifier: r.messageId });
    }
  }
  return { batchItemFailures };
}
