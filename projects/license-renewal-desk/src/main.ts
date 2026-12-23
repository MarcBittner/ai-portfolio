import path from "node:path";
import { fileURLToPath } from "node:url";
import { createApp } from "./app.js";
import { openDb } from "./db.js";

const port = Number(process.env.PORT ?? 8080);
const web = path.join(path.dirname(fileURLToPath(import.meta.url)), "web");

createApp(await openDb(), web).listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
