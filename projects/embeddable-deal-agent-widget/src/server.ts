import { Hono } from "hono";
import { upgradeWebSocket, websocket } from "@hono/bun";
import { z } from "zod";
import { runAgent } from "./agent.ts";
import { TENANTS } from "./data.ts";
import { openDb } from "./db.ts";
import { evaluate } from "./eval.ts";
import { gatewayChat } from "./llm.ts";
import { mcp } from "./mcp.ts";
import { queueSend } from "./tools.ts";

const db = await openDb({ useSnapshot: process.env.NODE_ENV === "production" });
const evalRows = await evaluate(db);
const gateway = process.env.LLM_GATEWAY_URL;
const chat = gateway ? gatewayChat(gateway) : null;

const Incoming = z.discriminatedUnion("type", [
  z.object({ type: z.literal("ask"), message: z.string().trim().min(1).max(300), useModel: z.boolean() }),
  z.object({ type: z.literal("decide"), approve: z.boolean() }),
]);

// ALLOWED_ORIGINS lists customer sites allowed to embed; the app's own origin is always allowed.
export function originAllowed(origin: string | undefined, host: string | undefined, extra = process.env.ALLOWED_ORIGINS ?? "") {
  if (!origin || !host) return false;
  try {
    return new URL(origin).host === host || extra.split(",").includes(origin);
  } catch {
    return false;
  }
}

export const app = new Hono();

app.use("*", async (c, next) => {
  await next();
  if (c.res.status === 101) return;
  const host = c.req.header("host") ?? "";
  c.header("content-security-policy",
    `default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self' ws://${host} wss://${host}; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`);
  c.header("x-content-type-options", "nosniff");
});

const file = (path: string, type: string) => () =>
  new Response(Bun.file(new URL(path, import.meta.url)), { headers: { "content-type": type, "cache-control": "no-cache" } });

app.get("/", file("../public/index.html", "text/html; charset=utf-8"));
app.get("/host.css", file("../public/host.css", "text/css"));
app.get("/host.js", file("../public/host.js", "text/javascript"));
app.get("/widget.js", file("../dist/widget.js", "text/javascript"));
app.get("/health", (c) => c.json({ status: "ok", gateway: Boolean(gateway) }));
app.get("/api/eval", (c) => c.json(evalRows));

app.post("/mcp", async (c) => {
  const tenant = TENANTS.find((t) => c.req.header("authorization") === `Bearer ${t.key}`);
  if (!tenant) return c.json({ error: "unknown key" }, 401);
  const msg = (await c.req.json().catch(() => ({}))) as Parameters<typeof mcp>[2];
  if (msg.id === undefined) return c.body(null, 202);
  return c.json(await mcp(db, tenant.id, msg));
});

app.get("/ws",
  async (c, next) => {
    if (!originAllowed(c.req.header("origin"), c.req.header("host"))) return c.text("origin not allowed", 403);
    if (!TENANTS.some((t) => t.key === c.req.query("key"))) return c.text("unknown widget key", 401);
    await next();
  },
  upgradeWebSocket((c) => {
    const tenant = TENANTS.find((t) => t.key === c.req.query("key"))!.id;
    // Caddy appends the real client address last.
    const visitor = c.req.header("x-forwarded-for")?.split(",").at(-1)?.trim() ?? "local";
    let pending: { account: string; body: string } | null = null;
    let busy = false;
    return {
      async onMessage(event, ws) {
        const send = (e: unknown) => ws.send(JSON.stringify(e));
        let data: unknown;
        try { data = JSON.parse(String(event.data)); } catch { return; }
        const msg = Incoming.safeParse(data);
        if (!msg.success) return send({ type: "error", text: "message rejected (1-300 characters)" });
        if (msg.data.type === "decide") {
          if (!pending) return send({ type: "error", text: "nothing is waiting for approval" });
          const { account, body } = pending;
          pending = null;
          if (!msg.data.approve) return send({ type: "decided", text: "Discarded. Nothing was sent." });
          const id = await queueSend(db, tenant, account, body);
          return send({ type: "decided", text: `Approved. Queued as outbox job #${id} (demo: no real email is sent).` });
        }
        if (busy) return send({ type: "error", text: "still answering the last question" });
        busy = true;
        pending = null;
        try {
          await runAgent({ db, chat, delayMs: 25 }, { tenant, message: msg.data.message, useModel: msg.data.useModel, visitor }, (e) => {
            if (e.type === "approval") pending = { account: e.account, body: e.body };
            send(e);
          });
        } catch (e) {
          console.error(e);
          send({ type: "error", text: "the agent failed on that request" });
        } finally {
          busy = false;
        }
      },
    };
  }),
);

export default { port: Number(process.env.PORT ?? 8080), fetch: app.fetch, websocket };
