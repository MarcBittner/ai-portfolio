import { fileURLToPath } from "node:url";
import { createApp } from "./app.ts";

const port = Number(process.env.PORT ?? 8080);
createApp(fileURLToPath(new URL("./public", import.meta.url))).listen(port, () => console.log(`listening on ${port}`));
