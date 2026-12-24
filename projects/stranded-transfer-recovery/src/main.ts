import { Desk } from "./desk.js";
import { server } from "./server.js";

const desk = new Desk(process.env.DB_PATH ?? ":memory:");
if (desk.list().length === 0) await desk.reset();
const app = server(desk, { logger: true, bodyLimit: 4096 });
await app.listen({ port: Number(process.env.PORT ?? 8080), host: "0.0.0.0" });
for (const signal of ["SIGINT", "SIGTERM"] as const) {
  process.once(signal, () => void app.close().then(() => process.exit(0)));
}
