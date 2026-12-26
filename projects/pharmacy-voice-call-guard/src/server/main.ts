import { fileURLToPath } from "node:url";
import { build } from "./app.js";

const app = build(fileURLToPath(new URL("../web", import.meta.url)));
await app.listen({ host: "0.0.0.0", port: Number(process.env.PORT ?? 8080) });
for (const signal of ["SIGTERM", "SIGINT"] as const) process.on(signal, () => void app.close().then(() => process.exit(0)));
