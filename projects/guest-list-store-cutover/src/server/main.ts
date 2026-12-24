import { join } from "node:path";
import { buildApp } from "./app.ts";
import { openPool } from "./db.ts";
import { prepare } from "./store.ts";

async function main(): Promise<void> {
  const url = process.env.DATABASE_URL;
  if (!url) throw new Error("DATABASE_URL is not set");
  const pool = openPool(url);
  await prepare(pool);
  const app = await buildApp(pool, process.env.WEB_DIST ?? join(process.cwd(), "dist/web"));
  await app.listen({ host: "0.0.0.0", port: Number(process.env.PORT ?? 8080) });
  for (const signal of ["SIGTERM", "SIGINT"] as const) {
    process.once(signal, () => void app.close().then(() => pool.end()).then(() => process.exit(0)));
  }
}

main().catch((error: Error) => {
  console.error(error.message);
  process.exit(1);
});
