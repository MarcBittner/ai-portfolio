import { fileURLToPath } from "node:url";
import { createApp } from "./app.ts";

const at = (path: string) => fileURLToPath(new URL(path, import.meta.url));
const port = Number(process.env.PORT ?? 8080);
const server = createApp({ web: at("./web"), requirements: at("../sample/requirements"), ...(process.env.LLM_GATEWAY_URL ? { gateway: process.env.LLM_GATEWAY_URL } : {}) });
server.listen(port, "0.0.0.0", () => console.log(`Listening on ${port}`));
for (const signal of ["SIGTERM", "SIGINT"] as const) process.on(signal, () => server.close(() => process.exit(0)).closeAllConnections());
