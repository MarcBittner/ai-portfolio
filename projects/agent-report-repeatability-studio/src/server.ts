import path from "node:path";
import { fileURLToPath } from "node:url";
import { createApp, modelFromEnv } from "./app.js";

const webDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../web/dist");
const port = Number(process.env.PORT ?? 8080);

createApp({ webDir, model: modelFromEnv(process.env), stepMs: 250 }).listen(port, () => console.log(`listening on ${port}`));
