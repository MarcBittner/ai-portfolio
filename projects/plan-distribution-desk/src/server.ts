import { fileURLToPath } from "node:url";
import { buildApp } from "./app.js";
import { gatewayAsk } from "./llm.js";
import { Store } from "./store.js";

const store = new Store(process.env.DATABASE_URL ?? "postgresql://postgres@localhost:5432/postgres", gatewayAsk());
await store.init();
const app = buildApp(store, process.env.WEB_DIST ?? fileURLToPath(new URL("../web", import.meta.url)));
await app.listen({ host: "0.0.0.0", port: Number(process.env.PORT ?? 8080) });
