import fastifyStatic from "@fastify/static";
import Fastify from "fastify";
import type { FastifyInstance } from "fastify";
import type { Pool } from "pg";
import { z } from "zod";
import { readSql } from "./config.ts";
import { Refused, readDataset } from "./intake.ts";
import * as store from "./store.ts";

const id = z.string().min(1).max(120).refine((s) => !s.includes("\0"));
const moveBody = z.strictObject({
  weddings: z.array(id).min(1).max(100), freezeDays: z.int().min(0).max(90), phoneWindow: z.int().min(0).max(365),
});
const shipBody = z.strictObject({ fixes: z.array(z.enum(["compare", "marker", "ledger", "count", "trigger"])).min(1) });
const settleBody = z.strictObject({
  action: z.enum(["carry", "back"]), choices: z.record(id, z.enum(["phone", "website"])).default({}),
});

function read<T>(schema: z.ZodType<T>, body: unknown): T {
  const parsed = schema.safeParse(body);
  if (parsed.success) return parsed.data;
  const issue = parsed.error.issues[0]!;
  throw new Refused(422, `${issue.path.join(".") || "body"}: ${issue.message}`);
}

/** The lines of the worker's SQL that each fix adds, cut out of the file that runs. */
export function fixSql(source: string): Record<string, string> {
  const parts: Record<string, string> = {};
  for (const m of source.matchAll(/^( *)-- \[(\w+)\]\n([\s\S]*?)(?=^ *-- \[)/gm)) {
    if (m[2] !== "end") parts[m[2]!] = m[3]!.split("\n").map((l) => l.replace(m[1]!, "")).join("\n").trim();
  }
  return parts;
}

/** A replay keeps one connection busy for seconds. Own exports wait in a short line, so the board stays quick. */
function oneAtATime(limit: number) {
  let waiting = 0;
  let last: Promise<unknown> = Promise.resolve();
  return <T>(work: () => Promise<T>): Promise<T> => {
    if (waiting >= limit) throw new Refused(429, "Other exports are being checked. Try again in half a minute.");
    waiting += 1;
    const run = last.then(work).finally(() => { waiting -= 1; });
    last = run.catch(() => undefined);
    return run;
  };
}

export async function buildApp(pool: Pool, webDir?: string): Promise<FastifyInstance> {
  const app = Fastify({ bodyLimit: 3 * 1024 * 1024 });
  const checking = oneAtATime(4);
  const sql = fixSql(readSql("replay.sql"));

  app.setErrorHandler((error: Error & { statusCode?: number; code?: string }, _request, reply) => {
    if (error instanceof Refused) return reply.code(error.status).send({ error: error.message, ...error.detail });
    if (error.code === "57014") return reply.code(424).send({ error: "The replay took too long. Send fewer weddings or events." });
    if (error.statusCode === 413) return reply.code(413).send({ error: "The export is larger than 3 MB. Send fewer weddings." });
    if (error.statusCode && error.statusCode < 500) return reply.code(error.statusCode).send({ error: error.message });
    console.error(error.message);
    return reply.code(500).send({ error: "The database did not answer. Nothing was changed. Try again." });
  });

  app.get("/health", async (_request, reply) => {
    try {
      await pool.query("SELECT 1");
      return { status: "ok" };
    } catch {
      return reply.code(503).send({ status: "database unavailable" });
    }
  });
  app.get("/api/board", async () => ({ board: await store.readBoard(pool), sql }));
  app.post("/api/moves", async (request) => {
    const body = read(moveBody, request.body);
    return store.move(pool, body.weddings, body);
  });
  app.post("/api/ship", async (request) => ({ board: await store.ship(pool, read(shipBody, request.body).fixes) }));
  app.post("/api/reconnect", async () => store.reconnect(pool));
  app.post<{ Params: { id: string } }>("/api/weddings/:id/settle", async (request) => {
    const body = read(settleBody, request.body);
    return { board: await store.settle(pool, read(id, request.params.id), body.action, body.choices) };
  });
  app.post("/api/reset", async () => {
    await store.reset(pool);
    return { board: await store.readBoard(pool) };
  });
  app.post("/api/check", async (request) => {
    const data = readDataset(request.body);
    return { board: await checking(() => store.check(pool, data)) };
  });

  app.setNotFoundHandler((request, reply) => (request.url.startsWith("/api/")
    ? reply.code(404).send({ error: "There is no such address." }) : reply.redirect("/")));

  if (webDir) await app.register(fastifyStatic, { root: webDir });
  return app;
}
