import { join } from "node:path";
import express from "express";
import { draftNote } from "./note";
import { Platform } from "./platform";

const MAX_VISITS = 40;

export function createApp() {
  const app = express();
  const visits = new Map<string, Platform>();
  const served = { "2xx": 0, "4xx": 0, "5xx": 0 };
  // Each page load gets its own incident, so one visitor cannot change what another sees.
  const platformFor = (req: express.Request): Platform => {
    const id = (req.get("x-visit") ?? "shared").slice(0, 40);
    const platform = visits.get(id) ?? new Platform();
    visits.delete(id);
    visits.set(id, platform);
    if (visits.size > MAX_VISITS) visits.delete(visits.keys().next().value!);
    return platform;
  };
  app.disable("x-powered-by");
  app.use(express.json({ limit: "2kb" }));
  app.use((req, res, next) => {
    const started = Date.now();
    res.on("finish", () => {
      const group = `${Math.floor(res.statusCode / 100)}xx`;
      if (group === "2xx" || group === "4xx" || group === "5xx") served[group] += 1;
      if (req.path.startsWith("/api/")) console.log(JSON.stringify({ method: req.method, path: req.path, status: res.statusCode, ms: Date.now() - started }));
    });
    next();
  });

  app.get("/health", (_req, res) => void res.json({ status: "ok" }));
  app.get("/metrics", (_req, res) => {
    const lines = Object.entries(served).map(([code, n]) => `http_responses_total{code="${code}"} ${n}`);
    res.type("text/plain").send(`${lines.join("\n")}\nincidents_open_in_memory ${visits.size}\n`);
  });
  app.get("/api/state", (_req, res) => void res.json(platformFor(_req).state()));
  app.post("/api/reset", (req, res) => {
    const platform = platformFor(req);
    const scenario = req.body?.scenario;
    if (scenario !== "bad-release" && scenario !== "provider-timeout") return void res.status(400).json({ error: "unknown scenario" });
    platform.reset(scenario);
    res.json(platform.state());
  });
  app.get("/api/analysis", (req, res) => void res.json(platformFor(req).analysis()));
  app.get("/api/proof", (req, res) => {
    const proof = platformFor(req).prove();
    if (!proof) return void res.status(409).json({ error: "nothing to prove: no accepted cause with a fix" });
    res.json(proof);
  });
  app.post("/api/fix", (req, res) => {
    const platform = platformFor(req);
    if (!platform.apply(req.body?.id)) return void res.status(409).json({ error: "that fix is not supported by the data" });
    res.json(platform.state());
  });
  app.post("/api/recover", (req, res) => {
    const platform = platformFor(req);
    if (!platform.fixApplied()) return void res.status(409).json({ error: "apply the fix first" });
    platform.recover(req.body?.checkFirst !== false);
    res.json(platform.state());
  });
  app.post("/api/note", async (req, res) => void res.json(await draftNote(platformFor(req))));
  app.use(express.static(join(__dirname, "../public")));
  return app;
}
