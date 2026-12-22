import type { AddressInfo } from "node:net";
import type { Server } from "node:http";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createApp } from "../src/app.js";
import { openDb, reset, type Db } from "../src/db.js";
import { consume } from "../src/lambda.js";
import { localQueue, sqsQueue, type Queue } from "../src/queue.js";
import { start } from "../src/service.js";

let db: Db, server: Server, base: string, queue: Queue;
const post = (path: string, body: object) => fetch(base + path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });

beforeAll(async () => {
  db = await openDb();
  await reset(db);
  queue = localQueue(db, { baseUrl: "" });
  server = createApp(db, queue).listen(0);
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
afterAll(async () => { server.close(); await db.close(); });

describe("api", () => {
  it("accepts a verification and the queue finishes it", async () => {
    expect((await post("/api/verifications", { scenario: "clean" })).status).toBe(202);
    await queue.drain();
    const state = (await (await fetch(`${base}/api/state`)).json()) as { verifications: { status: string }[] };
    expect(state.verifications[0]!.status).toBe("verified");
  });

  it("answers bad input with 400 and a decided item with 409", async () => {
    expect((await post("/api/verifications", { scenario: "nope" })).status).toBe(400);
    expect((await post("/api/verifications/1/resolve", { note: "late" })).status).toBe(409);
  });
});

describe("SQS", () => {
  it("publishes the id with the delay in seconds", async () => {
    const sent: any[] = [];
    await sqsQueue("q-url", { send: (async (c: any) => sent.push(c.input)) as never }).publish(7, 1500);
    expect(sent).toEqual([{ QueueUrl: "q-url", MessageBody: '{"id":7}', DelaySeconds: 2 }]);
  });

  it("reports only the broken record for redelivery", async () => {
    const quiet: Queue = { kind: "t", publish: async () => {}, drain: async () => {} };
    const id = await start(db, quiet, "terminated");
    const record = (messageId: string, body: string) => ({ messageId, body }) as never;
    const out = await consume({ Records: [record("good", JSON.stringify({ id })), record("bad", "{")] }, db, quiet);
    expect(out.batchItemFailures).toEqual([{ itemIdentifier: "bad" }]);
  });
});
