import fastifyStatic from "@fastify/static";
import swagger from "@fastify/swagger";
import swaggerUi from "@fastify/swagger-ui";
import Fastify from "fastify";
import { existsSync } from "node:fs";
import path from "node:path";
import { THRESHOLD } from "./check";
import { Chat, gatewayChat } from "./llm";
import { SAMPLES } from "./samples";
import { Office, Refused } from "./store";
import { Field, FIELDS, Values } from "./types";

export async function buildApp(chat: Chat = gatewayChat()) {
  const app = Fastify({ bodyLimit: 20_000, trustProxy: true });
  const office = new Office(chat);

  await app.register(swagger, { openapi: { info: { title: "Deed reader API", version: "1.0.0" } } });
  await app.register(swaggerUi, { routePrefix: "/docs" });

  app.setErrorHandler((err: Error & { statusCode?: number }, _req, reply) => {
    const status = err instanceof Refused ? err.status : (err.statusCode ?? 500);
    reply.status(status).send({ error: status < 500 ? err.message : "Something went wrong." });
  });

  const state = () => ({ samples: SAMPLES, roll: office.roll, transfers: office.transfers, stats: office.stats(), threshold: THRESHOLD });

  app.get("/health", async () => ({ status: "ok" }));
  app.get("/api/state", async () => state());

  app.post<{ Body: { sampleId?: string; text?: string; useModel?: boolean } }>(
    "/api/read",
    { schema: { body: { type: "object", properties: { sampleId: { type: "string" }, text: { type: "string", maxLength: 4000 }, useModel: { type: "boolean" } } } } },
    async (req) => {
      const sample = SAMPLES.find((s) => s.id === req.body.sampleId);
      const text = req.body.text?.trim() || sample?.text;
      if (!text) throw new Refused("Pick a sample or paste the text of a deed.", 400);
      const title = sample && text === sample.text ? sample.title.replace(/^\d\. /, "") : "Pasted deed";
      const transfer = await office.read(title, text, req.body.useModel === true, req.ip);
      return { ...state(), transfer };
    },
  );

  app.post<{ Params: { id: string }; Body: { action: "approve" | "return"; values?: Values; confirmed?: Field[]; note?: string } }>(
    "/api/transfers/:id/decide",
    {
      schema: {
        body: {
          type: "object",
          required: ["action"],
          properties: {
            action: { type: "string", enum: ["approve", "return"] },
            values: { type: "object", additionalProperties: false, properties: Object.fromEntries(FIELDS.map((f) => [f, { type: "string", maxLength: 200 }])) },
            confirmed: { type: "array", items: { type: "string", enum: [...FIELDS] } },
            note: { type: "string", maxLength: 300 },
          },
        },
      },
    },
    async (req) => {
      const b = req.body;
      const transfer = office.decide(req.params.id, b.action, b.values ?? {}, b.confirmed ?? [], b.note ?? "");
      return { ...state(), transfer };
    },
  );

  app.post("/api/reset", async () => {
    office.reset();
    return state();
  });

  const web = path.join(__dirname, "..", "public");
  if (existsSync(web)) await app.register(fastifyStatic, { root: web });
  return app;
}
