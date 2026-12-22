import fastifyStatic from "@fastify/static";
import Fastify, { type FastifyInstance } from "fastify";
import { existsSync } from "node:fs";
import { MARKER_NAMES, type Marker } from "./rules.js";
import { Refused, type Store } from "./store.js";

const number = { type: "number" } as const;
const text = { type: "string", minLength: 1, maxLength: 40 } as const;

export function buildApp(store: Store, webDist?: string): FastifyInstance {
  const app = Fastify({ bodyLimit: 4096 });

  app.setErrorHandler((error, _request, reply) => {
    if (error instanceof Refused) return reply.code(409).send({ error: error.message });
    if (error.validation) return reply.code(400).send({ error: error.message });
    console.error(error);
    return reply.code(500).send({ error: "Something went wrong." });
  });

  app.get("/health", async () => ({ ok: true }));
  app.get("/api/state", async () => store.state());

  app.post<{ Body: { kit: string; member: string; marker: Marker; value: number; unit: string } }>(
    "/api/readings",
    {
      schema: {
        body: {
          type: "object",
          required: ["kit", "member", "marker", "value", "unit"],
          properties: { kit: text, member: text, marker: { enum: Object.keys(MARKER_NAMES) }, value: number, unit: text },
        },
      },
    },
    async (request) => store.ingest(request.body),
  );

  const act = async (work: Promise<void>) => {
    await work;
    return store.state();
  };
  type Id = { Params: { id: string } };

  app.post<Id & { Body: { factor?: number; offset?: number; high?: number } }>(
    "/api/changes/:id/revise",
    { schema: { body: { type: "object", properties: { factor: number, offset: number, high: number } } } },
    (request) => act(store.revise(Number(request.params.id), request.body)),
  );
  app.post<Id>("/api/changes/:id/review", (request) => act(store.review(Number(request.params.id))));
  app.post<Id & { Body: { reviewer: string } }>(
    "/api/changes/:id/approve",
    { schema: { body: { type: "object", required: ["reviewer"], properties: { reviewer: text } } } },
    (request) => act(store.approve(Number(request.params.id), request.body.reviewer)),
  );
  app.post<Id>("/api/changes/:id/signoff", (request) => act(store.signOff(Number(request.params.id))));
  app.post<Id>("/api/changes/:id/deploy", (request) => act(store.deploy(Number(request.params.id))));
  app.post("/api/rollback", () => act(store.rollback()));
  app.post("/api/reset", () => act(store.reset()));
  app.post<{ Body: { engineer: string; note: string } }>(
    "/api/notes",
    { schema: { body: { type: "object", required: ["engineer", "note"], properties: { engineer: text, note: { type: "string", maxLength: 280 } } } } },
    (request) => act(store.note(request.body.engineer, request.body.note)),
  );

  if (webDist && existsSync(webDist)) app.register(fastifyStatic, { root: webDist });
  return app;
}
