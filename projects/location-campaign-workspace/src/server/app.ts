import { existsSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import fastifyStatic from "@fastify/static";
import Fastify, { type FastifyInstance } from "fastify";
import { z } from "zod";
import { RULES, type Audience, type Campaign, type RuleId } from "../shared/types.js";
import { ask, specSchema } from "./ask.js";
import { openDb } from "./db.js";
import { measure } from "./measure.js";
import { audienceDevices, compareRules, places } from "./visits.js";

const MAX_SAVED = 200;
const audienceBody = z.object({ name: z.string().trim().min(1).max(60), spec: specSchema });
const campaignBody = z.object({
  audienceId: z.string(),
  name: z.string().trim().min(1).max(60),
  budget: z.number().int().min(100).max(1_000_000),
  holdoutPercent: z.number().int().min(5).max(50),
});

export function buildApp(gateway = process.env.LLM_GATEWAY_URL): FastifyInstance {
  const db = openDb();
  const app = Fastify({ bodyLimit: 4096 });
  let next = 1;

  app.addHook("onSend", async (_req, reply) => {
    reply.header("x-content-type-options", "nosniff");
    reply.header("content-security-policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:");
  });
  app.setErrorHandler((err, _req, reply) => {
    if (err instanceof z.ZodError) return reply.code(400).send({ error: err.issues.map((i) => `${i.path.join(".")}: ${i.message}`).join("; ") });
    return reply.code(err.statusCode ?? 500).send({ error: err.statusCode ? err.message : "server error" });
  });

  const audiences = (): Audience[] =>
    (db.prepare("SELECT a.id, a.name, a.spec, COUNT(m.device) AS devices FROM audiences a LEFT JOIN members m ON m.audience_id = a.id GROUP BY a.id ORDER BY a.rowid").all() as {
      id: string;
      name: string;
      spec: string;
      devices: number;
    }[]).map((r) => ({ ...r, spec: JSON.parse(r.spec) }));

  const trim = () => {
    const old = db.prepare("SELECT id FROM audiences ORDER BY rowid DESC LIMIT -1 OFFSET ?").all(MAX_SAVED) as { id: string }[];
    for (const { id } of old) for (const table of ["members WHERE audience_id", "campaigns WHERE audience_id", "audiences WHERE id"]) db.prepare(`DELETE FROM ${table} = ?`).run(id);
  };

  app.get("/health", async () => ({ status: "ok" }));
  app.get("/api/places", async (req) => {
    const rule = z.enum(RULES.map((r) => r.id) as [RuleId, ...RuleId[]]).default("workspace").parse((req.query as { rule?: string }).rule);
    return { places: places(db, rule), comparison: compareRules(db) };
  });
  app.post("/api/audiences/preview", async (req) => ({ devices: audienceDevices(db, specSchema.parse(req.body)).length }));
  app.get("/api/audiences", async () => audiences());
  app.post("/api/audiences", async (req, reply) => {
    const body = audienceBody.parse(req.body);
    const id = `aud-${next++}`;
    const devices = audienceDevices(db, body.spec);
    db.transaction(() => {
      db.prepare("INSERT INTO audiences VALUES (?,?,?)").run(id, body.name, JSON.stringify(body.spec));
      const add = db.prepare("INSERT INTO members VALUES (?,?)");
      for (const d of devices) add.run(id, d);
      trim();
    })();
    return reply.code(201).send({ id, name: body.name, spec: body.spec, devices: devices.length } satisfies Audience);
  });
  app.post("/api/campaigns", async (req, reply) => {
    const body = campaignBody.parse(req.body);
    if (!db.prepare("SELECT 1 FROM audiences WHERE id = ?").get(body.audienceId)) return reply.code(404).send({ error: "audience not found" });
    const campaign: Campaign = { id: `cmp-${next++}`, ...body };
    db.prepare("INSERT INTO campaigns VALUES (?,?,?,?,?)").run(campaign.id, campaign.audienceId, campaign.name, campaign.budget, campaign.holdoutPercent);
    return reply.code(201).send(measure(db, campaign));
  });
  app.post("/api/ask", async (req) => ask(db, z.object({ question: z.string().trim().min(3).max(300) }).parse(req.body).question, gateway));

  const web = join(fileURLToPath(new URL(".", import.meta.url)), "../web");
  if (existsSync(web)) app.register(fastifyStatic, { root: web });
  return app;
}
