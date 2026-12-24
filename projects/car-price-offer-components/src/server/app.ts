import { ApolloServer } from "@apollo/server";
import { expressMiddleware } from "@as-integrations/express4";
import express, { type Request, type Response } from "express";
import { randomUUID } from "node:crypto";
import path from "node:path";
import { renderPage, selectionFrom } from "./render";
import { schema, type Context } from "./schema";

const PAGES = ["/", "/dealer", "/defect", "/components"];

function visitor(req: Request, res: Response): string {
  const known = /(?:^|;\s*)visitor=([0-9a-f-]{36})/.exec(req.headers.cookie ?? "")?.[1];
  if (known) return known;
  const fresh = randomUUID();
  res.cookie("visitor", fresh, { httpOnly: true, sameSite: "lax", maxAge: 86_400_000 });
  return fresh;
}

export async function createApp() {
  const app = express();
  app.disable("x-powered-by");
  const apollo = new ApolloServer<Context>({ schema, introspection: true });
  await apollo.start();

  app.get("/health", (_req, res) => { res.json({ ok: true }); });
  app.use("/graphql", express.json({ limit: "16kb" }), expressMiddleware(apollo, {
    context: async ({ req, res }) => ({ visitor: visitor(req, res) }),
  }));
  app.use(express.static(path.resolve(process.cwd(), "public"), { index: false }));
  app.get(PAGES, async (req, res) => {
    try {
      const html = await renderPage(req.originalUrl, visitor(req, res), selectionFrom(req.query));
      res.set("Cache-Control", "private, no-store").type("html").send(html);
    } catch (e) {
      console.error(e);
      res.status(500).type("text").send("The page could not be built.");
    }
  });
  app.use((_req, res) => { res.status(404).type("text").send("Not found"); });
  return app;
}
