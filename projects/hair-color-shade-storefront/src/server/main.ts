import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createApp } from "./app";
import { gateway } from "./gateway";

const client = join(dirname(fileURLToPath(import.meta.url)), "../client");
const port = Number(process.env.PORT ?? 8080);
const server = createApp(client, gateway()).listen(port, () => console.log(`listening on ${port}`));
process.on("SIGTERM", () => server.close(() => process.exit(0)));
