import fastifyStatic from "@fastify/static";
import Fastify, { type FastifyInstance, type FastifyRequest } from "fastify";
import { existsSync } from "node:fs";
import { answer } from "./answer.js";
import { evaluate } from "./eval.js";
import { mcp } from "./mcp.js";
import { CLAUSES, PARTICIPANTS, PLAN_NAME } from "./plan.js";
import { Refused, ROLES, verifyChain, type Role, type Store, type Who } from "./store.js";

function who(request: FastifyRequest): Who {
  const space = String(request.headers["x-visitor"] ?? "anonymous");
  const role = String(request.headers["x-role"] ?? "services") as Role;
  if (!/^[A-Za-z0-9-]{1,40}$/.test(space) || !ROLES.includes(role)) throw new Refused("Bad visitor or role.", 400);
  return { space, role };
}

export function buildApp(store: Store, webDist?: string): FastifyInstance {
  const app = Fastify({ bodyLimit: 4096 });

  app.setErrorHandler((error, _request, reply) => {
    if (error instanceof Refused) return reply.code(error.status).send({ error: error.message });
    if (error.validation || (error.statusCode && error.statusCode < 500)) return reply.code(error.statusCode ?? 400).send({ error: error.message });
    console.error(error);
    return reply.code(500).send({ error: "Something went wrong." });
  });

  app.get("/health", async () => ({ ok: true }));
  app.get("/api/plan", async () => ({ plan: PLAN_NAME, clauses: CLAUSES, participants: PARTICIPANTS }));
  app.get("/api/requests", async (request) => store.requests(who(request)));

  const text = { type: "string", minLength: 3, maxLength: 600 } as const;
  app.post<{ Body: { participant: string; message: string } }>(
    "/api/requests",
    { schema: { body: { type: "object", required: ["participant", "message"], properties: { participant: { type: "string" }, message: text } } } },
    async (request) => ({ id: await store.submit(who(request), request.body.participant, request.body.message) }),
  );
  app.post<{ Params: { id: string; decision: "approve" | "return" } }>(
    "/api/requests/:id/:decision",
    { schema: { params: { type: "object", properties: { id: { type: "integer", minimum: 1, maximum: 2147483647 }, decision: { enum: ["approve", "return"] } } } } },
    async (request) => {
      await store.decide(who(request), Number(request.params.id), request.params.decision);
      return { ok: true };
    },
  );
  app.post("/api/reset", async (request) => {
    await store.reset(who(request));
    return { ok: true };
  });
  app.post<{ Body: { question: string } }>(
    "/api/ask",
    { schema: { body: { type: "object", required: ["question"], properties: { question: text } } } },
    async (request) => answer(store, request.body.question, who(request).space),
  );
  app.get("/api/audit", async (request) => {
    const rows = await store.audit(who(request).space);
    const altered = structuredClone(rows);
    if (altered.length > 1) altered[1].body.detail = "Ready to approve (edited)";
    return { rows, check: verifyChain(rows), alteredCopy: verifyChain(altered) };
  });
  app.get("/api/quality", async () => ({ evaluation: evaluate(), calls: await store.monitor() }));
  app.post("/mcp", async (request, reply) => {
    const out = await mcp(store, who(request), (request.body ?? {}) as Parameters<typeof mcp>[2]);
    return out ?? reply.code(202).send();
  });

  if (webDist && existsSync(webDist)) app.register(fastifyStatic, { root: webDist });
  return app;
}
