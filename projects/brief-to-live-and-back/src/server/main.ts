import { mkdirSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { serve } from "@hono/node-server";
import { serveStatic } from "@hono/node-server/serve-static";
import { Desk } from "./engine";
import { app } from "./http";

const dir = process.env.DATA_DIR ?? join(tmpdir(), "brief-desk");
mkdirSync(dir, { recursive: true });

function open(): Desk {
  const file = join(dir, "desk.db");
  try {
    return new Desk(file);
  } catch (e) {
    // A file cut off by a hard stop is not worth a demo that cannot start.
    console.error("The database could not be opened, starting with an empty one:", e);
    for (const end of ["", "-wal", "-shm"]) rmSync(file + end, { force: true });
    return new Desk(file);
  }
}

const desk = open();
const web = app(desk);
const root = process.env.WEB_DIST ?? "./dist/client";
web.use("/assets/*", serveStatic({ root, onFound: (_, c) => c.header("Cache-Control", "public, max-age=31536000, immutable") }));
web.get("/", serveStatic({ root, path: "index.html" }));

const work = setInterval(() => {
  try {
    desk.drain();
  } catch (e) {
    console.error(e);
  }
}, 500);
const server = serve({ fetch: web.fetch, port: Number(process.env.PORT ?? 8080), hostname: "0.0.0.0" }, (i) => console.log(`listening on ${i.port}`));
for (const signal of ["SIGTERM", "SIGINT"] as const)
  process.on(signal, () => {
    clearInterval(work);
    server.close(() => {
      desk.close();
      process.exit(0);
    });
    setTimeout(() => process.exit(0), 2000).unref();
  });
