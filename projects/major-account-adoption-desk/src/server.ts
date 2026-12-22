import { serve } from "@hono/node-server";
import { serveStatic } from "@hono/node-server/serve-static";
import { createApp } from "./app";

const app = createApp();
app.use("/*", serveStatic({ root: "./dist/web" }));
serve({ fetch: app.fetch, port: Number(process.env.PORT ?? 8080) });
