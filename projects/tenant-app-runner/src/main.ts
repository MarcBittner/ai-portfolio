import { serve } from "@hono/node-server";
import { api } from "./api.js";

const port = Number(process.env.PORT ?? 8080);
serve({ fetch: api.fetch, port }, () => console.log(`listening on ${port}`));
process.on("SIGTERM", () => process.exit(0));
