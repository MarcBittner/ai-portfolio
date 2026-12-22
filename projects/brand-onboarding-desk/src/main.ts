import { fileURLToPath } from "node:url";
import pg from "pg";
import { createApp, schema } from "./app.js";
import { Store } from "./store.js";

const store = new Store(new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 5 }));
await store.reset(schema());
const port = Number(process.env.PORT ?? 8080);
createApp(store, fileURLToPath(new URL("../web", import.meta.url))).listen(port, () => console.log(`listening on ${port}`));
