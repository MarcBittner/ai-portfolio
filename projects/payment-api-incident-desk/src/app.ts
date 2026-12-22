import express from "express";
import { fileURLToPath } from "node:url";
import { randomUUID } from "node:crypto";
import { isInstitution, LiabilityApi, NO_FIXES, type ApiRequest, type LogEntry } from "./api.ts";
import { SimulatedInstitutions, seeded } from "./institutions.ts";
import { replay } from "./replay.ts";

const ACCOUNT = /^acc_([a-z]+)_\d{1,6}$/;

export function createApp() {
  const app = express();
  const live = new LiabilityApi(new SimulatedInstitutions(seeded(3)), { idempotency: true, breaker: true, cache: true });

  app.disable("x-powered-by");
  app.use(express.json({ limit: "2kb" }));
  app.use(express.static(fileURLToPath(new URL("../public", import.meta.url))));

  app.get("/health", (_req, res) => void res.json({ ok: true }));

  const send = (res: express.Response, entry: LogEntry) => {
    console.log(JSON.stringify({ request: entry.id, path: entry.path, status: entry.status, code: entry.code, ms: entry.latencyMs }));
    res.status(entry.status).set("x-request-id", entry.id).json({
      request_id: entry.id,
      code: entry.code,
      message: entry.message,
      payment_id: entry.status < 300 ? entry.paymentId : undefined,
      latency_ms: entry.latencyMs,
    });
  };

  app.get("/v1/accounts/:account/liabilities", (req, res) => {
    const institution = ACCOUNT.exec(req.params.account)?.[1];
    if (!isInstitution(institution)) return void res.status(404).json({ code: "unknown_account" });
    const request: ApiRequest = { id: randomUUID(), method: "GET", institution, accountId: req.params.account };
    send(res, live.handle(request, Date.now()));
  });

  app.post("/v1/payments", (req, res) => {
    const key = req.get("idempotency-key");
    if (!key || key.length > 80) return void res.status(400).json({ code: "idempotency_key_required" });
    const { account_id: account, amount_cents: amount } = req.body ?? {};
    const institution = typeof account === "string" ? ACCOUNT.exec(account)?.[1] : undefined;
    if (!isInstitution(institution)) return void res.status(404).json({ code: "unknown_account" });
    if (!Number.isInteger(amount) || amount <= 0 || amount > 10_000_000) return void res.status(422).json({ code: "invalid_amount" });
    send(res, live.handle({ id: randomUUID(), method: "POST", institution, accountId: account, amountCents: amount, idempotencyKey: key }, Date.now()));
  });

  app.post("/api/replay", (req, res) => {
    const fixes = { ...NO_FIXES };
    for (const name of Object.keys(fixes) as (keyof typeof fixes)[]) fixes[name] = req.body?.[name] === true;
    res.json(replay(fixes));
  });

  return app;
}
