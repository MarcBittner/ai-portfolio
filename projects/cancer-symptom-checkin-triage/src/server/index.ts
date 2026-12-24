import { fileURLToPath } from "node:url";
import { createApp } from "./app.js";
import { MySqlStore } from "./mysql.js";
import { seed } from "./seed.js";
import { CareService } from "./service.js";

const store = new MySqlStore(process.env.DATABASE_URL ?? "mysql://root@localhost:3306/checkins");
let ready = false;

const app = createApp({
  service: new CareService(store),
  reset: () => seed(store),
  ready: () => ready,
  webDir: fileURLToPath(new URL("../web", import.meta.url)),
});
app.listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
process.on("SIGTERM", () => process.exit(0));

for (;;) {
  try {
    await store.migrate();
    await seed(store);
    ready = true;
    break;
  } catch (error) {
    console.log(`waiting for MySQL: ${(error as Error).message}`);
    await new Promise((r) => setTimeout(r, 2000));
  }
}
