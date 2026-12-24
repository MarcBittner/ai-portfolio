import { fileURLToPath } from "node:url";
import { createApp } from "./app";

const port = Number(process.env.PORT ?? 8080);
const { app, stop } = await createApp({ webRoot: process.env.WEB_ROOT ?? fileURLToPath(new URL("../web", import.meta.url)) });
const server = app.listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
for (const signal of ["SIGTERM", "SIGINT"] as const)
  process.on(signal, () => {
    stop();
    server.close(() => process.exit(0));
    server.closeAllConnections();
  });
