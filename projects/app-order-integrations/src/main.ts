import { buildApp } from "./app.js";
import { openDb } from "./db.js";

const pool = await openDb();
const { app, worker, reset } = buildApp(pool);
await app.listen({ port: Number(process.env.PORT ?? 8080), host: "0.0.0.0" });
await reset();
worker.start();

for (const signal of ["SIGINT", "SIGTERM"] as const) {
  process.once(signal, () => void app.close().then(() => pool.end()).then(() => process.exit(0)));
}
