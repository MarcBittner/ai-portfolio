import { readFileSync } from "node:fs";
import Fastify, { type FastifyServerOptions } from "fastify";
import { Desk, Refused } from "./desk.js";
import { ACTIONS, BEHAVIOURS, type Action, type Behaviour } from "./types.js";

export const RECIPIENTS = ["Coffee exporter, Colombia", "Furniture maker, Vietnam", "Parts supplier, Mexico"];

const page = (name: string) => readFileSync(new URL(`../public/${name}`, import.meta.url), "utf8");

export function server(desk: Desk, options: FastifyServerOptions = {}) {
  const app = Fastify(options);

  app.setErrorHandler((error: Error & { validation?: unknown; statusCode?: number }, request, reply) => {
    if (error instanceof Refused) {
      const id = (request.params as { id?: string } | undefined)?.id;
      return reply.status(error.status).send({
        error: error.message,
        ...(id && error.status === 409 ? { transfer: desk.get(id) } : {}),
      });
    }
    if (error.validation) return reply.status(422).send({ error: error.message });
    request.log.error(error);
    const status = error.statusCode && error.statusCode < 500 ? error.statusCode : 500;
    return reply.status(status).send({ error: status === 500 ? "Something went wrong." : error.message });
  });

  app.get("/health", async () => {
    desk.db.prepare("SELECT 1").get();
    return { status: "ok" };
  });

  for (const [path, file, type] of [
    ["/", "index.html", "text/html"],
    ["/app.js", "app.js", "text/javascript"],
    ["/style.css", "style.css", "text/css"],
  ] as const) {
    app.get(path, async (_request, reply) => reply.type(`${type}; charset=utf-8`).send(page(file)));
  }

  app.get("/api/transfers", async () => ({ recipients: RECIPIENTS, transfers: desk.list() }));

  app.get<{ Params: { id: string } }>("/api/transfers/:id", async (request) => desk.get(request.params.id));

  app.post<{ Body: { recipient: string; cents: number; behaviour: Behaviour }; Headers: { "idempotency-key": string } }>(
    "/api/transfers",
    {
      schema: {
        headers: {
          type: "object",
          required: ["idempotency-key"],
          properties: { "idempotency-key": { type: "string", minLength: 8, maxLength: 80 } },
        },
        body: {
          type: "object",
          required: ["recipient", "cents", "behaviour"],
          properties: {
            recipient: { type: "string", enum: RECIPIENTS },
            cents: { type: "integer", minimum: 100, maximum: 1_000_000_000 },
            behaviour: { type: "string", enum: [...BEHAVIOURS] },
          },
        },
      },
    },
    async (request, reply) => {
      const transfer = await desk.create({ ...request.body, idempotencyKey: request.headers["idempotency-key"] });
      // 424: the transfer exists, but the partner did not answer.
      return reply.status(transfer.status === "unknown" ? 424 : 201).send(transfer);
    },
  );

  app.post<{ Params: { id: string }; Body: { action: Action } }>(
    "/api/transfers/:id/actions",
    {
      schema: {
        body: { type: "object", required: ["action"], properties: { action: { type: "string", enum: [...ACTIONS] } } },
      },
    },
    async (request) => desk.act(request.params.id, request.body.action),
  );

  app.post("/api/reset", async () => {
    await desk.reset();
    return { status: "reset" };
  });

  return app;
}
