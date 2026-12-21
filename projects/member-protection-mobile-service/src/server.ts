import { buildApp } from "./app.ts";

const { server, pipeline } = buildApp(Date.now, process.env.DB_PATH ?? ":memory:");
setInterval(() => pipeline.tick(), 500).unref();
server.listen(Number(process.env.PORT ?? 8080), "0.0.0.0", () => console.log("member-protection-mobile-service listening"));
