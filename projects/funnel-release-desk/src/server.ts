import { fileURLToPath } from "node:url";
import { gatewayWriter } from "./agent.js";
import { createApp } from "./app.js";
import { Store } from "./db.js";

const web = fileURLToPath(new URL("../web", import.meta.url));
const port = Number(process.env.PORT ?? 8080);
createApp(new Store(), process.env.LLM_GATEWAY_URL ? gatewayWriter : undefined, web)
  .listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
