import express from "express";
import { join } from "node:path";
import { Platform, SAMPLE_ORDERS, type Order } from "./engine";

const sessions = new Map<string, Platform>();

function platform(id: string | undefined): Platform {
  const key = (id ?? "anon").slice(0, 64);
  let p = sessions.get(key);
  if (!p) {
    p = new Platform();
    sessions.set(key, p);
    if (sessions.size > 200) sessions.delete(sessions.keys().next().value!);
  }
  return p;
}

export function createApp() {
  const app = express();
  app.use(express.json({ limit: "20kb" }));
  const sid = (req: express.Request) => req.header("x-session") ?? undefined;

  app.get("/health", (_req, res) => void res.json({ ok: true }));
  app.get("/api/state", (req, res) => void res.json(platform(sid(req)).snapshot()));
  app.get("/api/samples", (_req, res) => void res.json(SAMPLE_ORDERS));

  app.post("/api/webhooks/orders", (req, res) => {
    const key = req.header("idempotency-key");
    const o = req.body as Partial<Order>;
    if (!key) return void res.status(400).json({ error: "Idempotency-Key header required" });
    if (!o?.id || !o.carrier || !o.hsCode) return void res.status(400).json({ error: "order needs id, carrier, hsCode" });
    const { job, duplicate } = platform(sid(req)).intake(o as Order, key);
    res.status(duplicate ? 200 : 202).json({ duplicate, job });
  });

  app.post("/api/worker/drain", (req, res) => {
    const p = platform(sid(req));
    res.json({ ran: p.drain(), state: p.snapshot() });
  });

  app.post("/api/dlq/:jobId/replay", (req, res) => {
    try {
      const p = platform(sid(req));
      const job = p.replay(req.params.jobId, typeof req.body?.hsCode === "string" ? req.body.hsCode : undefined);
      res.json({ job });
    } catch (e) {
      res.status(409).json({ error: (e as Error).message });
    }
  });

  app.post("/api/tracking/:shipmentId", (req, res) => {
    const { eventId, seq, status, at } = req.body ?? {};
    if (typeof eventId !== "string" || typeof seq !== "number" || typeof status !== "string") {
      return void res.status(400).json({ error: "eventId, seq, status required" });
    }
    res.json(platform(sid(req)).trackingEvent(req.params.shipmentId, { eventId, seq, status, at: String(at ?? "") }));
  });

  app.post("/api/reset", (req, res) => {
    sessions.delete((sid(req) ?? "anon").slice(0, 64));
    res.json({ ok: true });
  });

  const web = join(__dirname, "..", "web");
  app.use(express.static(web));
  app.get("*", (_req, res) => void res.sendFile(join(web, "index.html")));
  return app;
}
