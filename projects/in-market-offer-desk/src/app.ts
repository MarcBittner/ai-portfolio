import { randomUUID } from "node:crypto";
import express, { type Request, type Response } from "express";
import { parseCampaign } from "./domain.js";
import { orderPayload, parseOrder, sign, verify } from "./shopify.js";
import type { Store } from "./store.js";

export function createApp(store: Store, secret: string, webDist?: string) {
  const app = express();
  app.disable("x-powered-by");

  const receive = async (body: Buffer, hmac: string | undefined, webhookId: string | undefined) => {
    if (!verify(body, hmac, secret)) return { status: 401, body: { error: "Signature does not match" } };
    if (!webhookId) return { status: 400, body: { error: "Missing webhook id" } };
    let order;
    try {
      order = parseOrder(JSON.parse(body.toString("utf8")));
    } catch (err) {
      return { status: 422, body: { error: (err as Error).message } };
    }
    try {
      return { status: 200, body: { stored: await store.recordOrder(webhookId, order) } };
    } catch (err) {
      if ((err as { code?: string }).code === "23503") return { status: 422, body: { error: "Unknown shopper" } };
      throw err;
    }
  };

  const deliver = (payload: unknown, webhookId: string) => {
    const body = Buffer.from(JSON.stringify(payload));
    return receive(body, sign(body, secret), webhookId);
  };

  app.post("/api/webhooks/shopify/orders-create", express.raw({ type: "*/*", limit: "64kb" }), async (req, res, next) => {
    try {
      const body = Buffer.isBuffer(req.body) ? req.body : Buffer.alloc(0);
      const out = await receive(body, req.get("x-shopify-hmac-sha256"), req.get("x-shopify-webhook-id"));
      res.status(out.status).json(out.body);
    } catch (err) {
      next(err);
    }
  });

  app.use(express.json({ limit: "16kb" }));

  const route = (handler: (req: Request, res: Response) => Promise<unknown>) => (req: Request, res: Response) =>
    handler(req, res).catch((err: Error) => {
      console.error(err);
      res.status(500).json({ error: "Something went wrong on the server" });
    });

  const campaignId = (req: Request) => {
    const id = Number(req.params.id);
    return Number.isInteger(id) && id > 0 && id < 2 ** 31 ? id : 0;
  };

  app.get("/health", route(async (_req, res) => {
    await store.pool.query("SELECT 1");
    res.json({ ok: true });
  }));

  app.get("/api/overview", route(async (_req, res) => res.json(await store.overview())));

  app.post("/api/preview", route(async (req, res) => {
    let input;
    try {
      input = parseCampaign(req.body);
    } catch (err) {
      return res.status(400).json({ error: (err as Error).message });
    }
    const { forecast, samples } = await store.preview(input);
    return res.json({ forecast, samples });
  }));

  app.post("/api/campaigns", route(async (req, res) => {
    try {
      return res.status(201).json({ id: await store.launch(parseCampaign(req.body)) });
    } catch (err) {
      return res.status(400).json({ error: (err as Error).message });
    }
  }));

  app.get("/api/campaigns/:id", route(async (req, res) => {
    const out = await store.report(campaignId(req));
    return out ? res.json(out) : res.status(404).json({ error: "No such campaign" });
  }));

  app.post("/api/campaigns/:id/simulate", route(async (req, res) => {
    const orders = await store.simulatedOrders(campaignId(req));
    if (!orders) return res.status(409).json({ error: "This campaign's week was already simulated" });
    for (const o of orders) await deliver(o.payload, o.webhookId);
    return res.json({ delivered: orders.length });
  }));

  let last: { payload: unknown; webhookId: string } | null = null;
  app.post("/api/demo/shopify-order", route(async (req, res) => {
    const again = req.body?.again === true && last;
    if (!again) {
      const id = Date.now() * 100 + Math.floor(Math.random() * 100);
      const shopperId = 1 + Math.floor(Math.random() * 600);
      last = { webhookId: randomUUID(), payload: orderPayload({ id, shopperId, totalUsd: 98, discountUsd: 0, campaignId: null }) };
    }
    const out = await deliver(last!.payload, last!.webhookId);
    return res.status(out.status).json(out.body);
  }));

  app.post("/api/reset", route(async (_req, res) => {
    last = null;
    await store.reset();
    res.json({ ok: true });
  }));

  if (webDist) app.use(express.static(webDist));
  return app;
}
