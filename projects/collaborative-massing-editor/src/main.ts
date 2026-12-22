import { join } from "node:path";
import { start } from "./server.js";

const port = Number(process.env.PORT ?? 8080);
start(port, join(__dirname, "public"));
console.log(`listening on ${port}`);
