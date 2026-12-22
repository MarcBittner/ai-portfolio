import { fileURLToPath } from "node:url";
import { createApp } from "./app.js";
import { openDb } from "./db.js";
import { localQueue, sqsQueue } from "./queue.js";

const db = await openDb();
const queue = process.env.SQS_QUEUE_URL ? sqsQueue(process.env.SQS_QUEUE_URL) : localQueue(db);
const port = Number(process.env.PORT || 8080);
createApp(db, queue, fileURLToPath(new URL("../web/dist", import.meta.url))).listen(port, () => console.log(`listening on ${port} (${db.engine}, ${queue.kind})`));
