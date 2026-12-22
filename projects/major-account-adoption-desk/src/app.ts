import { Hono } from "hono";
import { brief, type Chat, gateway } from "./brief";
import { ACCOUNTS, type Account } from "./data";
import { forecast, nextActions, productSignals, scorecard, structureDeal, suggestedCommit, type Terms } from "./rules";

const ids = (v: unknown): string[] => (Array.isArray(v) ? v.filter((x) => typeof x === "string").slice(0, 50) : []);

function terms(body: any): Terms | null {
  const t = { years: Number(body?.years), annualCommit: Number(body?.annualCommit), discount: Number(body?.discount), ramp: !!body?.ramp };
  const ok = [1, 2, 3].includes(t.years) && t.annualCommit >= 0 && t.annualCommit <= 100_000_000 && t.discount >= 0 && t.discount <= 40;
  return ok ? t : null;
}

export function createApp(chat: Chat = gateway) {
  const app = new Hono();
  const find = (id: string): Account | undefined => ACCOUNTS.find((a) => a.id === id);
  app.get("/health", (c) => c.json({ ok: true }));
  // Stateless on purpose: each visitor sends the blockers they have cleared, so visitors never see each other's edits.
  app.post("/api/portfolio", async (c) => {
    const cleared = ids((await c.req.json().catch(() => ({}))).cleared);
    return c.json({ accounts: ACCOUNTS.map((a) => scorecard(a, cleared)), signals: productSignals(ACCOUNTS, cleared) });
  });
  app.post("/api/accounts/:id", async (c) => {
    const a = find(c.req.param("id"));
    if (!a) return c.json({ error: "unknown account" }, 404);
    const cleared = ids((await c.req.json().catch(() => ({}))).cleared);
    return c.json({ account: a, score: scorecard(a, cleared), actions: nextActions(a, cleared),
      forecast: forecast(a, 3, cleared), suggested: suggestedCommit(a, { years: 3, discount: 15, ramp: true }, cleared) });
  });
  app.post("/api/accounts/:id/deal", async (c) => {
    const a = find(c.req.param("id"));
    const body = await c.req.json().catch(() => null);
    const t = terms(body);
    if (!a) return c.json({ error: "unknown account" }, 404);
    if (!t) return c.json({ error: "years 1 to 3, discount 0 to 40, commit 0 or more" }, 400);
    return c.json(structureDeal(a, t, ids(body.cleared)));
  });
  app.post("/api/accounts/:id/brief", async (c) => {
    const a = find(c.req.param("id"));
    if (!a) return c.json({ error: "unknown account" }, 404);
    const cleared = ids((await c.req.json().catch(() => ({}))).cleared);
    return c.json(await brief(a, cleared, c.req.header("cf-connecting-ip") ?? "local", chat));
  });
  return app;
}
