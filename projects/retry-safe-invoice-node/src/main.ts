import { fileURLToPath } from "node:url";
import { startApp } from "./server.js";

const port = Number(process.env.PORT ?? 8080);
await startApp({
  port,
  webDir: process.env.WEB_DIR ?? fileURLToPath(new URL("../../web/dist", import.meta.url)),
  gatewayUrl: process.env.LLM_GATEWAY_URL,
});
console.log(`listening on ${port}`);
process.on("SIGTERM", () => process.exit(0));
