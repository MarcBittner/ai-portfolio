import { readFileSync } from "node:fs";
import Fastify from "fastify";
import type pg from "pg";
import { SERVICES, type Service } from "./db.js";
import { cancelOrder, Conflict, fixEmail, placeOrder, placeOrderInline, type NewOrder } from "./orders.js";
import { httpSender, MODES, Outside, type Call, type Mode } from "./outside.js";
import { clientUpdate, snapshot } from "./report.js";
import { Worker, type Timing } from "./worker.js";

const MAX_ORDERS = 1500;
const BUYERS = ["Ava Ortiz", "Ben Kalu", "Cho Lin", "Dev Raman", "Eli Novak", "Fay Mensah", "Gus Haddad", "Ivy Larsen"];

export interface Options {
  delays?: { slow: number; lost: number };
  timing?: Partial<Timing>;
  timeoutMs?: number;
}

export function buildApp(pool: pg.Pool, opts: Options = {}) {
  const app = Fastify({ bodyLimit: 4096, forceCloseConnections: true });
  const outside = new Outside(pool, opts.delays);
  let base = "";
  const send = httpSender(() => base, opts.timeoutMs);
  const worker = new Worker(pool, send, opts.timing);
  let next = 0;

  const sample = (email?: string): NewOrder => {
    const buyer = BUYERS[next++ % BUYERS.length];
    return { buyer, email: email ?? `${buyer.split(" ")[0].toLowerCase()}@example.com`, cents: 4500 };
  };

  const buy = async (inline: boolean, order: NewOrder, key?: string) => {
    const started = performance.now();
    const result = inline ? await placeOrderInline(pool, order, send) : await placeOrder(pool, order, key);
    return { ...result, ms: Math.round(performance.now() - started) };
  };

  const room = async (adding: number) => {
    const { rows } = await pool.query("select count(*)::int as n from orders");
    if (rows[0].n + adding > MAX_ORDERS) throw new Conflict("the demo is full, press Reset demo");
  };

  app.addHook("onListen", async () => {
    const address = app.server.address();
    if (address && typeof address === "object") base = `http://127.0.0.1:${address.port}`;
  });

  app.setErrorHandler((error: Error & { statusCode?: number }, _req, reply) => {
    const status = error instanceof Conflict ? 409 : error.statusCode ?? 500;
    if (status >= 500) console.error(error);
    reply.code(status).send({ error: status >= 500 ? "something went wrong" : error.message });
  });

  const page = (file: string, type: string) => {
    const body = readFileSync(new URL(`../../public/${file}`, import.meta.url), "utf8");
    return async (_req: unknown, reply: { type: (t: string) => { send: (b: string) => unknown } }) => reply.type(type).send(body);
  };
  app.get("/", page("index.html", "text/html; charset=utf-8"));
  app.get("/app.js", page("app.js", "text/javascript; charset=utf-8"));

  app.get("/health", async () => {
    await pool.query("select 1");
    return { ok: true };
  });

  app.get("/api/state", async () => snapshot(pool, outside.modes, (s) => worker.paused(s)));

  app.get("/api/client-update", async () => ({ text: clientUpdate(await snapshot(pool, outside.modes, (s) => worker.paused(s))) }));

  const orderBody = {
    type: "object", required: ["buyer", "email", "cents"], additionalProperties: false,
    properties: {
      buyer: { type: "string", minLength: 1, maxLength: 60 },
      email: { type: "string", minLength: 3, maxLength: 80 },
      cents: { type: "integer", minimum: 100, maximum: 100000 },
    },
  };
  app.post<{ Body: NewOrder }>("/api/orders", { schema: { body: orderBody } }, async (req, reply) => {
    await room(1);
    const key = req.headers["idempotency-key"];
    const result = await placeOrder(pool, req.body, typeof key === "string" ? key.slice(0, 100) : undefined);
    return reply.code(result.repeated ? 200 : 201).send(result);
  });

  app.post<{ Body: { inline?: boolean; badEmail?: boolean } }>("/api/demo/buy", async (req) => {
    await room(1);
    return buy(Boolean(req.body?.inline), sample(req.body?.badEmail ? "eli@example,com" : undefined));
  });

  app.post<{ Body: { inline?: boolean } }>("/api/demo/rush", async (req) => {
    await room(100);
    const results = await Promise.all(Array.from({ length: 100 }, () => buy(Boolean(req.body?.inline), sample())));
    const times = results.map((r) => r.ms).sort((a, b) => a - b);
    return { count: times.length, medianMs: times[49], p95Ms: times[94], failed: results.filter((r) => "failed" in r && r.failed).length };
  });

  app.post<{ Params: { id: number } }>("/api/orders/:id/cancel",
    { schema: { params: { type: "object", properties: { id: { type: "integer" } } } } },
    async (req) => ({ result: await cancelOrder(pool, req.params.id) }));

  app.post<{ Params: { id: number }; Body: { email: string } }>("/api/orders/:id/email",
    { schema: { params: { type: "object", properties: { id: { type: "integer" } } }, body: { type: "object", required: ["email"], properties: { email: orderBody.properties.email } } } },
    async (req) => {
      await fixEmail(pool, req.params.id, req.body.email);
      return { ok: true };
    });

  app.post<{ Body: { service: Service; mode: Mode } }>("/api/demo/service",
    { schema: { body: { type: "object", required: ["service", "mode"], properties: { service: { enum: [...SERVICES] }, mode: { enum: [...MODES] } } } } },
    async (req) => {
      outside.modes[req.body.service] = req.body.mode;
      return { ok: true };
    });

  const reset = async () => {
    await pool.query("delete from orders");
    await pool.query("delete from outside_calls");
    outside.reset();
    worker.reset();
    next = 0;
    for (let i = 0; i < 4; i++) await placeOrder(pool, sample());
  };
  app.post("/api/demo/reset", async () => {
    await reset();
    return { ok: true };
  });

  app.post<{ Params: { service: Service }; Body: Omit<Call, "service" | "idemKey"> }>("/outside/:service",
    { schema: { params: { type: "object", properties: { service: { enum: [...SERVICES] } } } } },
    async (req, reply) => {
      // Only this process plays the vendors; visitors cannot post to them.
      if (req.ip !== "127.0.0.1" || req.headers["x-forwarded-for"]) return reply.code(403).send({ error: "internal only" });
      const key = req.headers["idempotency-key"];
      const out = await outside.receive({ ...req.body, service: req.params.service, idemKey: typeof key === "string" ? key : undefined });
      return reply.code(out.status).send(out.body);
    });

  app.addHook("onClose", async () => worker.stop());

  return { app, worker, outside, reset };
}
