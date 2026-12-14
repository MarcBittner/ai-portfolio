import express from "express";
import { ask } from "./ask.ts";
import { SENIORITIES } from "./data.ts";
import { loadTest } from "./load.ts";
import { matchProfile } from "./match.ts";
import { index } from "./search.ts";
import { filterSchema, validateFilter } from "./validate.ts";

export function createApp(publicDir: string) {
  const app = express();
  app.disable("x-powered-by");
  app.set("trust proxy", true);
  app.get("/health", (_req, res) => void res.json({ status: "ok", contacts: index.contacts.length }));
  app.use("/api", (req, res, next) => {
    res.set("access-control-allow-origin", "*").set("access-control-allow-headers", "content-type");
    if (req.method === "OPTIONS") return void res.sendStatus(204);
    next();
  });
  app.use(express.json({ limit: "8kb" }));

  app.get("/api/schema", (_req, res) => void res.json(filterSchema));
  app.get("/api/stats", (_req, res) => {
    const all = index.search({ filter: {}, limit: 1 });
    res.json({ contacts: all.total, facets: all.facets, seniorities: SENIORITIES });
  });
  app.post("/api/search", (req, res) => {
    const v = validateFilter(req.body?.filter ?? {});
    if (!v.ok) return void res.status(400).json({ error: v.error });
    res.json({ filter: v.filter, ...index.search({ filter: v.filter, limit: Number(req.body?.limit) || 20, offset: Number(req.body?.offset) || 0 }) });
  });
  app.post("/api/ask", async (req, res) => {
    const q = String(req.body?.q ?? "").slice(0, 200);
    if (!q.trim()) return void res.status(400).json({ error: "q is required" });
    const asked = await ask(q, req.ip ?? "", (f) => index.search({ filter: f, limit: 1 }).total);
    res.json({ ...asked, result: index.search({ filter: asked.filter, limit: 20 }) });
  });
  app.post("/api/match", (req, res) => void res.json(matchProfile(index, String(req.body?.name ?? ""), String(req.body?.company ?? ""))));
  app.post("/api/loadtest", async (req, res) => {
    const concurrent = Math.min(Math.max(Number(req.body?.concurrent) || 50, 1), 100);
    res.json(await loadTest(index, concurrent, 3));
  });
  app.use(express.static(publicDir));
  return app;
}
