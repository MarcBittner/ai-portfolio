import { join } from "node:path";
import { createApp } from "./app";

const { app, retry } = createApp({
  gateway: process.env.LLM_GATEWAY_URL,
  webDir: join(process.cwd(), "dist/web"),
  print: (line) => console.log(line),
});

setInterval(() => void retry(), 2000);
const port = Number(process.env.PORT ?? 8080);
app.listen(port, "0.0.0.0", () => console.log(JSON.stringify({ event: "listening", port })));
