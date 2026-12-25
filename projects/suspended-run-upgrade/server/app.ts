import "reflect-metadata";
import { fileURLToPath } from "node:url";
import { NestFactory } from "@nestjs/core";
import type { NestExpressApplication } from "@nestjs/platform-express";
import express from "express";
import { Errors, apiModule } from "./api.js";
import { advance } from "./engine.js";
import { makeTemplate } from "./spaces.js";
import { type Db, migrate } from "./store.js";

/** After a stop in the middle of something, runs go on by themselves and a move waits for a new worker. */
async function recover(db: Db): Promise<void> {
  await db.query("update jobs set state = 'stopped' where state = 'running'");
  const { rows } = await db.query("select space, id from runs where status = 'running'");
  for (const r of rows) await advance(db, r.space, r.id);
}

export async function build(db: Db): Promise<NestExpressApplication> {
  await migrate(db);
  await makeTemplate(db);
  await recover(db);
  const app = await NestFactory.create<NestExpressApplication>(apiModule(db), { logger: ["error", "warn"], bodyParser: false });
  app.disable("x-powered-by");
  app.use(express.json({ limit: "1mb" }));
  app.use(express.static(fileURLToPath(new URL("../web", import.meta.url)), { setHeaders: (res, path) => path.endsWith(".html") && res.setHeader("cache-control", "no-cache") }));
  app.useGlobalFilters(new Errors());
  return app;
}
