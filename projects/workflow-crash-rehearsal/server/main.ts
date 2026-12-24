import { fileURLToPath } from "node:url";
import { buildApp } from "./app.js";

const app = await buildApp(fileURLToPath(new URL("../web", import.meta.url)));
await app.listen({ host: "0.0.0.0", port: Number(process.env.PORT ?? 8080) });
for (const signal of ["SIGTERM", "SIGINT"] as const) process.once(signal, () => void app.close().then(() => process.exit(0)));
