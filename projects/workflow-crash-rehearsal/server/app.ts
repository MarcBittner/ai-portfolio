import fastifyStatic from "@fastify/static";
import Fastify, { type FastifyInstance } from "fastify";
import { readRequest } from "./model.js";
import { BadAnswer, checkAnswer } from "./reading.js";
import { Rehearsal } from "./rehearse.js";
import { SAMPLE } from "./sample.js";
import { type Decision, FIELDS, GUARDS, SCENARIOS, type Guards, type Listing } from "./types.js";

const text = (maxLength: number, minLength = 0) => ({ type: "string", minLength, maxLength });
const strict = (properties: Record<string, object>) => ({ type: "object", additionalProperties: false, required: Object.keys(properties), properties });
const request = text(2000, 1);

const runShape = strict({
  request,
  listing: strict({ name: text(200), ...Object.fromEntries(FIELDS.map((f) => [f, text(200)])) }),
  changes: { type: "object", additionalProperties: false, properties: Object.fromEntries(FIELDS.map((f) => [f, text(200)])) },
  guards: strict(Object.fromEntries(GUARDS.map((g) => [g, { type: "boolean" }]))),
  scenario: { type: "integer", minimum: -1, maximum: SCENARIOS.length - 1 },
});
const runBody = { ...runShape, properties: { ...runShape.properties, decision: { enum: ["sent", "send"] } } };

const MAX_WAITING = 60;

export async function buildApp(files?: string): Promise<FastifyInstance> {
  const app = Fastify({ bodyLimit: 32_768, ajv: { customOptions: { coerceTypes: false, removeAdditional: false } } });
  const rehearsal = await Rehearsal.open();
  app.addHook("onClose", () => rehearsal.close());
  app.addHook("onSend", async (_, reply) => {
    reply.header("content-security-policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'");
    reply.header("x-content-type-options", "nosniff");
  });
  app.setErrorHandler((e: Error & { validation?: unknown; statusCode?: number }, _, reply) => {
    const status = e.validation ? 422 : (e.statusCode ?? 500);
    if (status >= 500) console.error(e);
    return reply.code(status).send({ error: e.validation ? `This cannot be run: ${e.message}.` : status >= 500 ? "The rehearsal itself failed. Press Run again." : status === 413 ? "This message is too long. It may hold 2000 characters." : "The server could not read this request." });
  });

  app.setNotFoundHandler((req, reply) =>
    req.method === "GET" && req.headers.accept?.includes("text/html") ? reply.redirect("/") : reply.code(404).send({ error: "There is nothing at this address." }));

  app.get("/health", () => ({ ok: true }));
  app.get("/api/start", async (_, reply) => {
    reply.header("cache-control", "no-store");
    return { request: SAMPLE.request, listing: SAMPLE.listing, scenarios: SCENARIOS, model: Boolean(process.env.LLM_GATEWAY_URL) };
  });

  app.post<{ Body: { request: string } }>("/api/read", { schema: { body: strict({ request }) } }, async (req, reply) => {
    const reading = await readRequest(req.body.request);
    if (Object.keys(reading.changes).length) return reading;
    return reply.code(422).send({ error: `${reading.why} The rules look for a phone number, opening hours, a web address, or an offer in quotes, and found none in this message.` });
  });

  let waiting = 0;
  app.post<{ Body: { request: string; listing: Listing; changes: object; guards: Guards; scenario: number; decision?: Decision } }>("/api/run", { schema: { body: runBody } }, async (req, reply) => {
    const { request, listing, guards, scenario, decision } = req.body;
    let changes;
    try {
      changes = checkAnswer(JSON.stringify(req.body.changes), request);
    } catch (e) {
      if (e instanceof BadAnswer) return reply.code(422).send({ error: `This cannot be run: ${e.message}.` });
      throw e;
    }
    if (waiting >= MAX_WAITING) return reply.code(429).send({ error: "Many people are rehearsing at the moment. Press Run again in a minute." });
    waiting++;
    try {
      return await rehearsal.run({ request, listing, changes }, SCENARIOS[scenario] ?? null, guards, decision);
    } finally {
      waiting--;
    }
  });

  if (files) await app.register(fastifyStatic, { root: files });
  return app;
}
