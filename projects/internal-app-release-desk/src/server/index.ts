import pg from "pg";
import { gatewayChat } from "./ask.js";
import { server } from "./server.js";
import { Store } from "./store.js";

const store = new Store(new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 5 }));
await store.init();
const chat = process.env.LLM_GATEWAY_URL ? gatewayChat(process.env.LLM_GATEWAY_URL) : null;
const port = Number(process.env.PORT ?? 8080);
server(store, process.env.WEB_DIST ?? "web-dist", chat).listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
