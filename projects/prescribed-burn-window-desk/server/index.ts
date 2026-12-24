import { resolve } from "node:path";
import { createApp } from "./app";
import { openDb } from "./db";

openDb().then((db) => {
  const port = Number(process.env.PORT ?? 8080);
  const old = () => new Date(Date.now() - 86_400_000).toISOString();
  const sweep = async () => {
    await db.run("DELETE FROM requests WHERE created_at < @t", { t: old() });
    await db.run("DELETE FROM audit WHERE logged_at < @t", { t: old() });
  };
  setInterval(() => void sweep().catch(console.error), 3_600_000).unref();
  createApp(db, { webDir: resolve("dist/web") }).listen(port, "0.0.0.0", () => console.log(`listening on ${port} (${db.engine})`));
});
