import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import fastifyStatic from "@fastify/static";
import Fastify, { type FastifyInstance } from "fastify";
import { z } from "zod";
import { Drill } from "./app/drill.ts";
import { EXAMPLES } from "./app/examples.ts";
import { BUDGET, type Runner } from "./app/run.ts";
import { checkPolicy, Policy } from "./core/policy.ts";
import { BackendUnavailable, type Caller, type Database, type Model } from "./core/ports.ts";

export type Deps = {
  db: Database;
  runner: Runner;
  callers: Caller[];
  policy: Policy;
  model: Model | null;
  rules: (question: string) => string | null;
  modelRunsPerDay?: number;
};

export function buildServer({ db, runner, callers, policy: shipped, model, rules, modelRunsPerDay = 400 }: Deps): FastifyInstance {
  const app = Fastify({ bodyLimit: 64 * 1024 });
  const drill = new Drill(runner);
  const callerId = z.string().refine((id) => callers.some((c) => c.id === id), "unknown caller");
  const caller = (id: string) => callers.find((c) => c.id === id)!;
  const Run = z.object({ sql: z.string().min(1).max(20_000), caller: callerId, policy: Policy }).strict();
  const Ask = z.object({ question: z.string().trim().min(3).max(500), caller: callerId, policy: Policy, visitor: z.string().regex(/^[\w-]{1,64}$/).optional() }).strict();
  const Check = z.object({ policy: Policy }).strict();
  const Break = z
    .object({ caller: callerId, policy: Policy, bug: z.enum(["none", "subqueries", "unions"]), seed: z.number().int().min(0).max(2 ** 31), count: z.number().int().min(1).max(200) })
    .strict();

  let day = "";
  let used = 0;
  const allowedModel = (): Model | null => {
    const today = new Date().toISOString().slice(0, 10);
    if (day !== today) [day, used] = [today, 0];
    return model && used++ < modelRunsPerDay ? model : null;
  };

  app.setErrorHandler((error, _request, reply) => {
    if (error instanceof z.ZodError) {
      const issue = error.issues[0]!;
      return reply.code(422).send({ error: `${issue.path.join(".") || "request"}: ${issue.message}` });
    }
    if (error instanceof BackendUnavailable) return reply.code(424).send({ error: "The database is busy or not answering. Nothing was run. Try again in a moment." });
    const status = (error as { statusCode?: number }).statusCode ?? 500;
    if (status < 500) return reply.code(status).send({ error: (error as Error).message });
    console.error(error);
    return reply.code(500).send({ error: "Something went wrong. No answer was returned." });
  });

  app.get("/health", () => ({ ok: true }));
  app.get("/api/start", async () => ({
    callers: callers.map(({ id, name }) => ({ id, name })), policy: shipped, catalog: await db.catalog(), examples: EXAMPLES, budget: BUDGET, model: Boolean(model),
  }));
  app.post("/api/run", async (request) => {
    const b = Run.parse(request.body);
    return runner.run(b.sql, caller(b.caller), b.policy);
  });
  app.post("/api/ask", async (request) => {
    const b = Ask.parse(request.body);
    return runner.ask(b.question, caller(b.caller), b.policy, allowedModel(), rules, b.visitor ?? "visitor");
  });
  app.post("/api/policy/check", async (request) => ({ issues: checkPolicy(Check.parse(request.body).policy, await db.catalog()) }));
  app.post("/api/drill", async (request) => {
    const b = Break.parse(request.body);
    return drill.start(caller(b.caller), b.policy, await db.catalog(), b.bug, b.seed, b.count);
  });
  app.post("/api/reset", async () => {
    await db.reset();
    return { ok: true };
  });

  const web = fileURLToPath(new URL("../web/dist", import.meta.url));
  if (existsSync(web)) app.register(fastifyStatic, { root: web });
  return app;
}
