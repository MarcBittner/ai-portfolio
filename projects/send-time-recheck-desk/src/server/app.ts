import express, { type ErrorRequestHandler } from "express";
import { draftCopy } from "./ai.js";
import { Campaign, Conflict } from "./campaign.js";
import { ProviderTimeout } from "./provider.js";

export function createApp(webDir: string, env: Record<string, string | undefined> = process.env) {
  const campaign = new Campaign();
  const app = express();
  app.disable("x-powered-by");

  app.get("/health", (_req, res) => void res.json({ status: "ok" }));
  app.get("/metrics", (_req, res) => {
    const lines = Object.entries(campaign.view().metrics).map(([name, value]) => `campaign_${name} ${value}`);
    res.type("text/plain").send(`${lines.join("\n")}\n`);
  });
  app.get("/api/campaign", (_req, res) => void res.json(campaign.view()));
  app.post("/api/recheck", (_req, res) => void res.json(campaign.recheck()));
  app.post("/api/draft", async (_req, res) => {
    campaign.requireQueued("The wording is locked once a send has started: a retry must send the same text.");
    res.json(campaign.setCopy(await draftCopy(env)));
  });
  app.post("/api/send", (_req, res) => void res.json(campaign.send()));
  app.post("/api/retry", (_req, res) => void res.json(campaign.retry()));
  app.post("/api/reset", (_req, res) => void res.json(campaign.reset()));

  app.use(express.static(webDir));

  const onError: ErrorRequestHandler = (error, _req, res, _next) => {
    // 424, not a gateway status: the provider failed, this service is fine.
    const status = error instanceof ProviderTimeout ? 424 : error instanceof Conflict ? 409 : 500;
    res.status(status).json({ error: status === 500 ? "Something went wrong." : error.message, view: campaign.view() });
  };
  app.use(onError);
  return app;
}
