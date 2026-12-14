import fastifyStatic from "@fastify/static";
import Fastify from "fastify";
import { existsSync } from "node:fs";
import path from "node:path";
import { openDb } from "./db";
import { Desk, Refused } from "./store";

export async function buildApp() {
  const app = Fastify({ bodyLimit: 10_000, trustProxy: true });
  let db = await openDb();
  let desk = new Desk(db);

  app.setErrorHandler((err: Error & { statusCode?: number }, _req, reply) => {
    if (err instanceof Refused) return reply.status(err.status).send({ error: err.message, code: err.code });
    const status = err.statusCode ?? 500;
    if (status >= 500) app.log.error(err);
    return reply.status(status).send({ error: status < 500 ? err.message : "Something went wrong." });
  });

  app.get("/health", async () => ({ status: "ok" }));
  app.get("/api/transcripts", async () => desk.list());
  app.get<{ Params: { id: string } }>("/api/transcripts/:id", async (req) => desk.view(req.params.id));

  app.post<{ Params: { id: string }; Body: { page: number; line: number; replacement: string; reason?: string } }>(
    "/api/transcripts/:id/errata",
    {
      schema: {
        body: {
          type: "object",
          required: ["page", "line", "replacement"],
          properties: {
            page: { type: "integer", minimum: 1 },
            line: { type: "integer", minimum: 1 },
            replacement: { type: "string", minLength: 1, maxLength: 400 },
            reason: { type: "string", maxLength: 400 },
          },
        },
      },
    },
    async (req, reply) => {
      const { page, line, replacement, reason } = req.body;
      const out = await desk.submit(req.params.id, page, line, replacement, reason ?? null);
      return reply.status(201).send(out);
    },
  );

  app.post<{ Params: { id: string }; Body: { decision: "accept" | "reject" } }>(
    "/api/errata/:id/decision",
    {
      schema: {
        body: { type: "object", required: ["decision"], properties: { decision: { enum: ["accept", "reject"] } } },
        params: { type: "object", properties: { id: { type: "integer" } } },
      },
    },
    async (req) => desk.decide(Number(req.params.id), req.body.decision),
  );

  app.post<{ Params: { id: string } }>("/api/transcripts/:id/certify", async (req) => desk.certify(req.params.id));

  app.post("/api/reset", async () => {
    await db.close();
    db = await openDb();
    desk = new Desk(db);
    return { ok: true };
  });

  const pub = path.join(__dirname, "..", "public");
  if (existsSync(pub)) await app.register(fastifyStatic, { root: pub });
  app.addHook("onClose", async () => {
    await db.close();
  });
  return app;
}
