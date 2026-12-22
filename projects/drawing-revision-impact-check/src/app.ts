import { readFileSync } from "node:fs";
import express, { type Request, type Response } from "express";
import { analyze } from "./analyze.js";
import { DrawingError, parseDxf } from "./dxf.js";
import { parseCsv } from "./ingest.js";
import { gatewayAsk, writeNote, type Ask } from "./note.js";
import type { Store } from "./store.js";

export const schema = () => readFileSync(new URL("./schema.sql", import.meta.url), "utf8");

export function createApp(store: Store, webDir?: string, askFor: (visitor: string) => Ask | undefined = gatewayAsk) {
  const app = express();
  app.disable("x-powered-by");
  app.use(express.json({ limit: "400kb" }));

  const run = async () => {
    const [d, parts, measurements] = await Promise.all([store.drawings(), store.parts(), store.measurements()]);
    return analyze(d.A, d.B, parts, measurements);
  };
  const route = (fn: (req: Request, res: Response) => Promise<unknown>) => (req: Request, res: Response) =>
    void fn(req, res).then((body) => res.json(body)).catch((e: unknown) => {
      if (e instanceof DrawingError) return res.status(422).json({ error: e.message });
      console.error(e);
      res.status(500).json({ error: "server error" });
    });
  const analysed = async () => {
    const result = await run();
    await store.logRun({ timings: result.timings, held: result.parts.filter((p) => p.disposition !== "pass").length });
    return { ...result, runs: await store.runs() };
  };

  app.get("/health", route(async () => {
    await store.pool.query("SELECT 1");
    return { ok: true };
  }));
  app.get("/api/analysis", route(analysed));
  app.get("/api/drawings", route(() => store.drawings()));
  app.post("/api/drawings/b", route(async (req) => {
    const dxf = typeof req.body?.dxf === "string" ? req.body.dxf : "";
    parseDxf(dxf);
    await store.saveRevB(dxf);
    return analysed();
  }));
  app.post("/api/measurements", route(async (req) => {
    const csv = typeof req.body?.csv === "string" ? req.body.csv.slice(0, 100_000) : "";
    const { rows, rejected } = parseCsv(csv, new Set((await store.parts()).map((p) => p.serial)));
    const counts = await store.ingest(rows);
    return { accepted: rows.length, ...counts, rejected };
  }));
  app.post("/api/note", route(async (req) => writeNote(await run(), askFor(req.ip ?? "visitor"))));
  app.post("/api/reset", route(async () => {
    await store.reset(schema());
    return { ok: true };
  }));

  app.use("/api", (_req, res) => void res.status(404).json({ error: "not found" }));
  if (webDir) app.use(express.static(webDir));
  return app;
}
