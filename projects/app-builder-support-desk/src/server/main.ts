import { fileURLToPath } from "node:url";
import { buildServer } from "./app.js";

const port = Number(process.env.PORT ?? 8080);
const web = fileURLToPath(new URL("../../web", import.meta.url));

buildServer(web).listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
