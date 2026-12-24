import express, { type ErrorRequestHandler, type Request } from "express";
import { draftCopy } from "./ai.js";
import { Campaign, Conflict, zeroCounts } from "./campaign.js";
import { ProviderTimeout } from "./provider.js";

export const MAX_VISITORS = 300;

export function createApp(webDir: string, env: Record<string, string | undefined> = process.env) {
  const totals = zeroCounts();
  const campaigns = new Map<string, Campaign>();

  /** Each browser tab names itself, so one visitor never lands in the middle of another's run. */
  function campaignOf(req: Request): Campaign {
    const id = /^[\w-]{1,64}$/.exec(req.get("x-visitor") ?? "")?.[0] ?? "no-id";
    const campaign = campaigns.get(id) ?? new Campaign(totals);
    // Set again on each use, so the first key in the map is the longest unused one.
    campaigns.delete(id);
    campaigns.set(id, campaign);
    if (campaigns.size > MAX_VISITORS) campaigns.delete(campaigns.keys().next().value!);
    return campaign;
  }

  const app = express();
  app.disable("x-powered-by");

  app.get("/health", (_req, res) => void res.json({ status: "ok" }));
  app.get("/metrics", (_req, res) => {
    const lines = Object.entries(totals).map(([name, value]) => `campaign_${name} ${value}`);
    res.type("text/plain").send(`${lines.join("\n")}\n`);
  });
  app.get("/api/campaign", (req, res) => void res.json(campaignOf(req).view()));
  app.post("/api/recheck", (req, res) => void res.json(campaignOf(req).recheck()));
  app.post("/api/draft", async (req, res) => {
    const campaign = campaignOf(req);
    campaign.requireQueued("The wording is locked once a send has started: a retry must send the same text.");
    res.json(campaign.setCopy(await draftCopy(env)));
  });
  app.post("/api/send", (req, res) => void res.json(campaignOf(req).send()));
  app.post("/api/retry", (req, res) => void res.json(campaignOf(req).retry()));
  app.post("/api/reset", (req, res) => void res.json(campaignOf(req).reset()));
  app.use("/api", (_req, res) => void res.status(404).json({ error: "There is nothing at this address." }));

  app.use(express.static(webDir));
  app.use((req, res) => {
    if (req.path === "/") return void res.status(404).type("text/plain").send("The page is not built yet. Run npm run build.\n");
    res.redirect("/");
  });

  const onError: ErrorRequestHandler = (error, req, res, _next) => {
    // 424, not a gateway status: the provider failed, this service is fine.
    if (error instanceof ProviderTimeout || error instanceof Conflict) {
      const status = error instanceof ProviderTimeout ? 424 : 409;
      return void res.status(status).json({ error: error.message, view: campaignOf(req).view() });
    }
    const status = error.status >= 400 && error.status < 500 ? error.status : 500;
    res.status(status).json({ error: status === 500 ? "Something went wrong. Try again." : "This request could not be read." });
  };
  app.use(onError);
  return app;
}
