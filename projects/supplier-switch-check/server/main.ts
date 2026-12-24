import { buildApp } from "./app.js";

const databaseUrl = process.env.DATABASE_URL;
if (!databaseUrl) throw new Error("DATABASE_URL is needed; start.sh sets one up");
const app = await buildApp({ databaseUrl, ...(process.env.PAUSE_MS ? { pauseMs: Number(process.env.PAUSE_MS) } : {}) });
await app.listen({ host: "0.0.0.0", port: Number(process.env.PORT ?? 8080) });
for (const signal of ["SIGTERM", "SIGINT"] as const) process.once(signal, () => process.exit(0));
