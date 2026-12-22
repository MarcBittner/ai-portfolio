import { readFileSync } from "node:fs";
import express, { type Request, type Response } from "express";
import { Conflict, type Store } from "./store.js";

export const schema = () => readFileSync(new URL("./schema.sql", import.meta.url), "utf8");

export function createApp(store: Store, webDist?: string) {
  const app = express();
  app.disable("x-powered-by");

  const route = (handler: (req: Request, res: Response) => Promise<unknown>) => (req: Request, res: Response) =>
    handler(req, res).catch((err: Error) => {
      if (err instanceof Conflict) return res.status(409).json({ error: err.message });
      console.error(err);
      return res.status(500).json({ error: "Something went wrong on the server" });
    });

  // One writer at a time: visitors share the demo, and two imports must not fight over one cursor.
  let queue: Promise<unknown> = Promise.resolve();
  const write = (path: string, work: (req: Request) => Promise<unknown>) =>
    app.post(path, route(async (req, res) => {
      const run = queue.then(() => work(req));
      queue = run.catch(() => {});
      const result = await run;
      res.json({ result: result ?? null, overview: await store.overview() });
    }));

  app.get("/health", route(async (_req, res) => {
    await store.pool.query("SELECT 1");
    res.json({ ok: true });
  }));
  app.get("/api/overview", route(async (_req, res) => res.json(await store.overview())));

  write("/api/connect/shopify", () => store.syncShop());
  write("/api/connect/ads", () => store.syncAds());
  write("/api/actions/:id", (req) => store.apply(String(req.params.id)));
  write("/api/reset", () => store.reset(schema()));

  if (webDist) app.use(express.static(webDist));
  return app;
}
