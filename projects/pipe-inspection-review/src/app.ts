import fastifyStatic from "@fastify/static";
import swagger from "@fastify/swagger";
import swaggerUi from "@fastify/swagger-ui";
import Fastify, { type FastifyInstance } from "fastify";
import { existsSync } from "node:fs";
import { join } from "node:path";
import { writeBrief } from "./brief";
import { CREEK, SCHOOL } from "./city";
import { evaluate } from "./eval";
import { H, renderFrame, W } from "./frames";
import { gatewayChat, type Chat } from "./llm";
import { runQuery, type Query } from "./query";
import { Store } from "./store";
import { DEFECT_TYPES, type DefectType } from "./types";
import { Workflows } from "./workflow";

const idParam = { type: "object", required: ["id"], properties: { id: { type: "string", maxLength: 20 } } } as const;

export async function buildApp(chat: Chat = gatewayChat()): Promise<FastifyInstance> {
  const app = Fastify({ trustProxy: true, bodyLimit: 8192 });
  const store = new Store();
  const workflows = new Workflows(store);
  let report: ReturnType<typeof evaluate> | undefined;

  await app.register(swagger, { openapi: { info: { title: "Pipe inspection review API", version: "1.0.0", description: "Sewer inspection findings, human review, risk and processing runs. All data is synthetic." } } });
  await app.register(swaggerUi, { routePrefix: "/docs" });

  app.get("/health", { schema: { summary: "Liveness" } }, async () => ({ ok: true }));

  app.get<{ Querystring: Query }>(
    "/api/segments",
    {
      schema: {
        summary: "Pipe segments with risk, filtered by defect severity, type and distance to a landmark",
        querystring: {
          type: "object",
          additionalProperties: false,
          properties: {
            minGrade: { type: "integer", minimum: 1, maximum: 5 },
            type: { type: "string", enum: [...DEFECT_TYPES] },
            near: { type: "string", enum: ["creek", "school"] },
            radiusM: { type: "integer", minimum: 10, maximum: 1000 },
          },
        },
      },
    },
    async (req) => ({ ...runQuery(store, req.query), creek: CREEK, school: SCHOOL }),
  );

  app.get<{ Params: { id: string } }>("/api/segments/:id", { schema: { summary: "One segment and its findings", params: idParam } }, async (req, reply) => {
    const s = store.segment(req.params.id);
    if (!s) return reply.code(404).send({ error: "unknown segment" });
    return { segment: store.view(s), findings: store.findingsFor(s.id) };
  });

  app.get<{ Params: { id: string } }>("/api/segments/:id/frame", { schema: { summary: "Raw RGB pixels of the unrolled pipe wall (base64)", params: idParam } }, async (req, reply) => {
    const s = store.segment(req.params.id);
    if (!s) return reply.code(404).send({ error: "unknown segment" });
    return { width: W, height: H, rgb: Buffer.from(renderFrame(s.seed).rgb).toString("base64") };
  });

  app.post<{ Params: { id: string }; Body: { action: "confirm" | "reject" | "relabel"; type?: DefectType } }>(
    "/api/findings/:id/review",
    {
      schema: {
        summary: "A reviewer confirms, rejects or relabels an AI finding",
        params: idParam,
        body: { type: "object", required: ["action"], additionalProperties: false, properties: { action: { type: "string", enum: ["confirm", "reject", "relabel"] }, type: { type: "string", enum: [...DEFECT_TYPES] } } },
      },
    },
    async (req, reply) => {
      if (req.body.action === "relabel" && !req.body.type) return reply.code(400).send({ error: "relabel needs a type" });
      const f = store.review(req.params.id, req.body.action, req.body.type);
      if (!f) return reply.code(404).send({ error: "unknown finding" });
      workflows.signal(f.segmentId);
      return f;
    },
  );

  app.post<{ Params: { id: string } }>("/api/segments/:id/work-order", { schema: { summary: "Draft a work order from reviewed findings only (409 while any label is unreviewed)", params: idParam } }, async (req, reply) => {
    const s = store.segment(req.params.id);
    if (!s) return reply.code(404).send({ error: "unknown segment" });
    const all = store.findingsFor(s.id);
    const open = all.filter((f) => f.status === "unreviewed").length;
    if (open) return reply.code(409).send({ error: `Blocked: ${open} AI label(s) on this pipe have not been reviewed.` });
    return writeBrief(s, all.filter((f) => f.status !== "rejected"), chat, req.ip);
  });

  app.post<{ Body: { segmentId: string; failures?: number } }>(
    "/api/runs",
    {
      schema: {
        summary: "Start a processing run; `failures` makes the detector time out that many times",
        body: { type: "object", required: ["segmentId"], additionalProperties: false, properties: { segmentId: { type: "string", maxLength: 20 }, failures: { type: "integer", minimum: 0, maximum: 5 } } },
      },
    },
    async (req, reply) => (store.segment(req.body.segmentId) ? workflows.start(req.body.segmentId, req.body.failures) : reply.code(404).send({ error: "unknown segment" })),
  );

  app.get<{ Params: { id: string } }>("/api/runs/:id", { schema: { summary: "A processing run and its event history", params: idParam } }, async (req, reply) => workflows.get(req.params.id) ?? reply.code(404).send({ error: "unknown run" }));

  app.get("/api/eval", { schema: { summary: "Detector precision and recall per class on 200 labelled synthetic frames" } }, async () => (report ??= evaluate()));

  app.post("/api/reset", { schema: { summary: "Put every label back to unreviewed" } }, async () => {
    store.reset();
    workflows.clear();
    return { ok: true };
  });

  const web = join(__dirname, "..", "public");
  if (existsSync(web)) await app.register(fastifyStatic, { root: web });
  return app;
}
