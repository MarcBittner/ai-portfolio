import express from "express";
import { existsSync } from "node:fs";
import { Conflict } from "./pms.js";
import { reset, type Db } from "./db.js";
import type { Queue } from "./queue.js";
import { SCENARIOS } from "./scenarios.js";
import { BadRequest, list, replay, resend, resolve, start } from "./service.js";

export function createApp(db: Db, queue: Queue, webRoot?: string) {
  const app = express();
  app.disable("x-powered-by");
  app.use(express.json({ limit: "8kb" }));
  app.get("/health", async (_req, res) => {
    await db.query("SELECT 1");
    res.json({ status: "ok", database: db.engine, queue: queue.kind });
  });
  app.get("/api/scenarios", (_req, res) => res.json(SCENARIOS.map(({ response: _r, fault: _f, ...s }) => s)));
  app.get("/api/state", async (_req, res, next) => list(db).then((s) => res.json({ ...s, database: db.engine, queue: queue.kind }), next));
  app.post("/api/verifications", async (req, res, next) => start(db, queue, String(req.body?.scenario), req.body?.faultInjection === true).then((id) => res.status(202).json({ id }), next));
  app.post("/api/verifications/:id/resend", async (req, res, next) => resend(db, queue, Number(req.params.id) | 0).then(() => res.status(202).json({ ok: true }), next));
  app.post("/api/verifications/:id/resolve", async (req, res, next) => resolve(db, Number(req.params.id) | 0, req.body ?? {}).then(() => res.json({ ok: true }), next));
  app.get("/api/verifications/:id/replay", async (req, res, next) => replay(db, Number(req.params.id) | 0).then((r) => res.json(r), next));
  app.post("/api/reset", async (_req, res, next) => reset(db).then(() => res.json({ ok: true }), next));
  if (webRoot && existsSync(webRoot)) app.use(express.static(webRoot));
  app.use((err: Error & { status?: number }, _req: express.Request, res: express.Response, _next: express.NextFunction) => {
    const status = err instanceof BadRequest ? 400 : err instanceof Conflict ? 409 : (err.status ?? 500);
    if (status === 500) console.error(err);
    res.status(status).json({ error: status === 500 ? "Something went wrong" : err.message });
  });
  return app;
}
