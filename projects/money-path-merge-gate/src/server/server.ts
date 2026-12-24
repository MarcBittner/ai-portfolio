import { fileURLToPath } from "node:url";
import { createApp } from "./app.js";

const webDir = fileURLToPath(new URL("../web", import.meta.url)).replace(/\/$/, "");
const port = Number(process.env.PORT ?? 8080);
createApp(webDir).listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
