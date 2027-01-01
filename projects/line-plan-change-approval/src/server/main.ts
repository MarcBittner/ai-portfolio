import { createServer } from "node:http";
import { join } from "node:path";
import { createApp } from "./app";

const port = Number(process.env.PORT || 8080);
const web = process.env.WEB_DIST || join(__dirname, "web");
createServer(createApp(web)).listen(port, () => console.log(`listening on ${port}`));
process.on("SIGTERM", () => process.exit(0));
