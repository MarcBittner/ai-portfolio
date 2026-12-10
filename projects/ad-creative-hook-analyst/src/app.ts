import express from "express";
import { createHandler } from "graphql-http/lib/use/express";
import { root, schema, type Context } from "./schema.ts";

export function createApp(publicDir: string) {
  const app = express();
  app.disable("x-powered-by");
  app.set("trust proxy", true);
  app.get("/health", (_req, res) => void res.json({ status: "ok" }));
  app.use(express.json({ limit: "8kb" }));
  app.all(
    "/graphql",
    createHandler({
      schema,
      rootValue: root,
      context: (req): Context => ({
        visitor: req.raw.ip ?? "",
        session: String(req.raw.headers["x-session"] ?? "anon").slice(0, 64),
      }),
    }),
  );
  app.use(express.static(publicDir));
  return app;
}
