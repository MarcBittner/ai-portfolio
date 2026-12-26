import { fileURLToPath } from "node:url";
import { createApp } from "./app.js";

const app = await createApp(fileURLToPath(new URL("../web", import.meta.url)));
await app.listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
