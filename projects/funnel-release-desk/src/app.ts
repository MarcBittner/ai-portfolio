import { randomUUID } from "node:crypto";
import express, { type Request, type Response, type NextFunction } from "express";
import { z } from "zod";
import { runAgent, type Writer } from "./agent.js";
import { Store } from "./db.js";
import { DOWNSELL_PRICE, Goal, Guardrails, PageSpec, PRODUCT, START_PAGE } from "./domain.js";
import { checkRelease, passed } from "./gates.js";
import { handleRpc } from "./mcp.js";
import { OrderRequest, platformPayload } from "./orders.js";
import { render } from "./render.js";
import { canary } from "./sim.js";

export class Refused extends Error {
  constructor(public status: number, message: string, public detail?: unknown) { super(message); }
}

export function release(store: Store, ws: string, draft: unknown, by: string) {
  const live = store.live(ws);
  const g = store.guardrails(ws);
  const checks = checkRelease(draft, live.page, g);
  if (!passed(checks)) throw new Refused(409, "Publishing is blocked until every check passes", checks);
  const page = PageSpec.parse(draft);
  const result = canary(live.page, page, g.canary_pct);
  const n = store.addVersion(ws, by, page, result.reason, result.promote);
  return { version: n, replaced: live.n, ...result };
}

export const state = (store: Store, ws: string) => ({
  product: PRODUCT, guardrails: store.guardrails(ws), live: store.live(ws), versions: store.versions(ws), downsell_price_cents: DOWNSELL_PRICE,
});

export function createApp(store = new Store(), writer?: Writer, webDir?: string) {
  const app = express();
  app.disable("x-powered-by");
  app.use(express.json({ limit: "16kb" }));

  const workspace = (req: Request) => {
    const given = req.header("x-workspace-id") ?? "";
    const id = /^[\w-]{8,64}$/.test(given) ? given : randomUUID();
    store.open(id);
    return id;
  };

  const hits = new Map<string, number[]>();
  const modelAllowed = (ip: string) => {
    const now = Date.now();
    const recent = (hits.get(ip) ?? []).filter((t) => now - t < 60_000);
    if (hits.size > 1000) hits.clear();
    hits.set(ip, [...recent, now]);
    return recent.length < 6;
  };

  app.get("/health", (_req, res) => { res.json({ ok: true }); });
  app.get("/api/state", (req, res) => { res.json(state(store, workspace(req))); });
  app.post("/api/reset", (req, res) => {
    const ws = workspace(req);
    store.drop(ws);
    store.open(ws);
    res.json(state(store, ws));
  });
  app.put("/api/guardrails", (req, res) => {
    const ws = workspace(req);
    store.setGuardrails(ws, Guardrails.parse(req.body));
    res.json(state(store, ws));
  });
  app.post("/api/preview", (req, res) => {
    const ws = workspace(req);
    const page = PageSpec.safeParse(req.body?.draft);
    res.json({ checks: checkRelease(req.body?.draft, store.live(ws).page, store.guardrails(ws)), html: page.success ? render(page.data) : null });
  });
  app.post("/api/agent", async (req, res, next) => {
    try {
      const ws = workspace(req);
      const body = z.object({ goal: Goal, previous: PageSpec.optional() }).strict().parse(req.body);
      const g = store.guardrails(ws);
      const run = await runAgent(body.goal, store.live(ws).page, g, body.previous, ws, modelAllowed(req.ip ?? "") ? writer : undefined);
      let published = null;
      if (g.agent_may_publish && passed(run.checks)) {
        published = release(store, ws, run.draft, "Agent");
        run.steps.push({ tool: "publish_canary", summary: published.reason });
      }
      res.json({ ...run, published, state: state(store, ws) });
    } catch (e) { next(e); }
  });
  app.post("/api/publish", (req, res) => {
    const ws = workspace(req);
    const published = release(store, ws, req.body?.draft, req.body?.by === "Agent" ? "Agent" : "Merchant");
    res.json({ published, state: state(store, ws) });
  });
  app.post("/api/rollback", (req, res) => {
    const ws = workspace(req);
    if (!store.setLive(ws, z.number().int().parse(req.body?.version))) throw new Refused(404, "No such version");
    res.json(state(store, ws));
  });
  app.post("/api/orders", (req, res) => {
    const ws = workspace(req);
    const body = OrderRequest.parse(req.body);
    const page = store.live(ws).page ?? START_PAGE;
    const lines = [{ sku: "DUSK-1", price_cents: page.price_cents }, ...(body.add_upsell ? [{ sku: "DUSK-ADD", price_cents: page.upsell_price_cents }] : [])];
    res.json(store.order(ws, body.idempotency_key, () => {
      const ref = `ord_${randomUUID().slice(0, 8)}`;
      return { ref, platform: body.platform, payload: platformPayload(body.platform, lines, ref) };
    }));
  });
  app.post("/mcp", (req, res) => {
    const reply = handleRpc(store, workspace(req), req.body);
    if (reply) res.json(reply);
    else res.status(202).end();
  });

  if (webDir) app.use(express.static(webDir));

  app.use((err: unknown, _req: Request, res: Response, _next: NextFunction) => {
    if (err instanceof Refused) res.status(err.status).json({ error: err.message, checks: err.detail });
    else if (err instanceof z.ZodError) res.status(422).json({ error: `${err.issues[0].path.join(".")}: ${err.issues[0].message}` });
    else if (err instanceof SyntaxError) res.status(400).json({ error: "Body is not valid JSON" });
    else { console.error(err); res.status(500).json({ error: "Something went wrong" }); }
  });
  return app;
}
