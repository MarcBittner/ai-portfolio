import { fileURLToPath } from "node:url";
import pg from "pg";
import { createApp } from "./app.js";
import { seed } from "./db.js";
import { gateway } from "./workflow.js";

const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 5 });
await seed(pool);
const url = process.env.LLM_GATEWAY_URL;
createApp(pool, url ? gateway(url) : null, fileURLToPath(new URL("../web", import.meta.url)))
  .listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
