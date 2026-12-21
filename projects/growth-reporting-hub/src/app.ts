import express from "express";
import { createHandler } from "graphql-http/lib/use/express";
import { appendChunk, OffsetError } from "./creative.ts";
import { CLIENTS } from "./data.ts";
import { handleMcp } from "./mcp.ts";
import { root, schema, type Context } from "./schema.ts";

const clientOf = (h: unknown) => (CLIENTS.some((c) => c.id === h) ? String(h) : "c1");

export function createApp(publicDir: string) {
  const app = express();
  app.disable("x-powered-by");
  app.set("trust proxy", true);
  app.get("/health", (_req, res) => void res.json({ status: "ok" }));
  app.put("/upload/:id", express.raw({ type: () => true, limit: "1mb" }), (req, res) => {
    try {
      res.json(appendChunk(req.params.id, Number(req.query.offset), req.body as Buffer));
    } catch (e) {
      res.status(e instanceof OffsetError ? 409 : 400).json({ error: (e as Error).message, expected: e instanceof OffsetError ? e.expected : undefined });
    }
  });
  app.use(express.json({ limit: "8kb" }));
  app.post("/mcp", (req, res) => void res.json(handleMcp(req.body, clientOf(req.headers["x-client"]))));
  app.all(
    "/graphql",
    createHandler({
      schema,
      rootValue: root,
      context: (req): Context => ({ visitor: req.raw.ip ?? "", clientId: clientOf(req.raw.headers["x-client"]) }),
    }),
  );
  app.use(express.static(publicDir));
  return app;
}
