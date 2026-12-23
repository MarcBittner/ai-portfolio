import { fileURLToPath } from "node:url";
import { createApp } from "./app.js";

const port = Number(process.env.PORT ?? 8080);
createApp(fileURLToPath(new URL("../web", import.meta.url))).listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
