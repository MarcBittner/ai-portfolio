import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import Fastify, { type FastifyRequest, type FastifyServerOptions } from "fastify";
import { Desk, Refused } from "./desk.js";
import { ACTIONS, BEHAVIOURS, type Action, type Behaviour } from "./types.js";

export const RECIPIENTS = ["Coffee exporter, Colombia", "Furniture maker, Vietnam", "Parts supplier, Mexico"];

const MAX_VISITS = 100;

const HINTS: Record<string, string> = {
  "/cents": "Enter an amount from $1.00 to $10,000,000.00.",
  "/recipient": "Choose a recipient from the list.",
  "/behaviour": `The behaviour must be one of: ${BEHAVIOURS.join(", ")}.`,
  "/action": `The action must be one of: ${ACTIONS.join(", ")}.`,
  "/idempotency-key": "The Idempotency-Key header must be 8 to 80 characters long.",
};

const page = (name: string) => readFileSync(new URL(`../public/${name}`, import.meta.url), "utf8");

/** A request without an X-Visit header works on the shared desk. The page gives each visit a desk of its own. */
export function server(shared: Desk, options: FastifyServerOptions = {}) {
  const app = Fastify(options);
  const visits = new Map<string, Desk>();

  const find = (request: FastifyRequest): Desk | undefined => {
    const visit = request.headers["x-visit"];
    if (visit === undefined) return shared;
    const desk = visits.get(String(visit));
    if (desk) {
      visits.delete(String(visit));
      visits.set(String(visit), desk);
    }
    return desk;
  };
  const deskOf = (request: FastifyRequest): Desk => {
    const desk = find(request);
    if (!desk) {
      throw new Refused("The server started again and your sample data is fresh. Nothing was done. Please start from the first step.", 410);
    }
    return desk;
  };
  const newVisit = async (): Promise<[string, Desk]> => {
    const visit = randomUUID();
    const desk = new Desk(":memory:");
    await desk.reset();
    visits.set(visit, desk);
    for (const [old, idle] of visits) {
      if (visits.size <= MAX_VISITS) break;
      visits.delete(old);
      idle.close();
    }
    return [visit, desk];
  };

  app.setErrorHandler((error: Error & { validation?: { instancePath: string }[]; statusCode?: number }, request, reply) => {
    if (error instanceof Refused) {
      const id = (request.params as { id?: string } | undefined)?.id;
      return reply.status(error.status).send({
        error: error.message,
        ...(id && error.status === 409 ? { transfer: deskOf(request).get(id) } : {}),
      });
    }
    if (error.validation) {
      return reply.status(422).send({ error: HINTS[error.validation[0]?.instancePath ?? ""] ?? error.message });
    }
    request.log.error(error);
    const status = error.statusCode && error.statusCode < 500 ? error.statusCode : 500;
    return reply.status(status).send({ error: status === 500 ? "Something went wrong." : error.message });
  });

  app.setNotFoundHandler((request, reply) => {
    reply.status(404);
    return request.headers.accept?.includes("text/html")
      ? reply.type("text/html; charset=utf-8").send('<!doctype html><meta name="viewport" content="width=device-width"><title>Page not found</title><p>There is no page here. <a href="/">Go to the transfers</a></p>')
      : reply.send({ error: "There is nothing at this address." });
  });

  app.get("/health", async () => {
    shared.db.prepare("SELECT 1").get();
    return { status: "ok" };
  });

  for (const [path, file, type] of [
    ["/", "index.html", "text/html"],
    ["/app.js", "app.js", "text/javascript"],
    ["/style.css", "style.css", "text/css"],
  ] as const) {
    app.get(path, async (_request, reply) => reply.type(`${type}; charset=utf-8`).send(page(file)));
  }

  app.get("/api/transfers", async (request) => {
    const known = find(request);
    const [visit, desk] = known ? [request.headers["x-visit"], known] : await newVisit();
    return { visit, recipients: RECIPIENTS, transfers: desk.list() };
  });

  app.get<{ Params: { id: string } }>("/api/transfers/:id", async (request) => deskOf(request).get(request.params.id));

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
      const transfer = await deskOf(request).create({ ...request.body, idempotencyKey: request.headers["idempotency-key"] });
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
    async (request) => deskOf(request).act(request.params.id, request.body.action),
  );

  app.post("/api/reset", async (request) => {
    await deskOf(request).reset();
    return { status: "reset" };
  });

  return app;
}
