import { randomBytes } from "node:crypto";
import { fileURLToPath } from "node:url";
import pg from "pg";
import { createApp } from "./app.js";
import { Store } from "./store.js";

const store = new Store(new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 5 }));
await store.reset();
const secret = process.env.SHOPIFY_WEBHOOK_SECRET ?? randomBytes(32).toString("hex");
const port = Number(process.env.PORT ?? 8080);
createApp(store, secret, fileURLToPath(new URL("../web", import.meta.url))).listen(port, () => console.log(`listening on ${port}`));
