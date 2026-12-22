import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import compression from "compression";
import express, { type Request, type Response } from "express";
import { render } from "../client/entry-server";
import { findShade } from "../shared/catalog";
import { runEvals } from "../shared/evals";
import { answerQuestion, type Complete } from "../shared/guidance";
import { DEFAULT_PROFILE, type Profile } from "../shared/match";
import { addDays, changeSubscription, newSession, price, SALONS, slots, validWeeks, type Session } from "../shared/store";

const MAX_SESSIONS = 500;
const today = () => new Date().toISOString().slice(0, 10);

function cleanProfile(raw: unknown): Profile {
  const p = (raw ?? {}) as Partial<Profile>;
  const oneOf = <T extends string>(v: unknown, list: T[], d: T) => (list.includes(v as T) ? (v as T) : d);
  const num = (v: unknown, lo: number, hi: number, d: number) => (typeof v === "number" && v >= lo && v <= hi ? v : d);
  return {
    level: num(p.level, 1, 10, DEFAULT_PROFILE.level),
    gray: num(p.gray, 0, 100, DEFAULT_PROFILE.gray),
    goal: oneOf(p.goal, ["cover-gray", "darker", "lighter", "refresh"], DEFAULT_PROFILE.goal),
    tone: oneOf(p.tone, ["cool", "neutral", "warm"], DEFAULT_PROFILE.tone),
    history: oneOf(p.history, ["none", "box-dye", "henna", "bleach"], DEFAULT_PROFILE.history),
    reaction: p.reaction === true,
  };
}

export function createApp(clientDir: string, complete?: Complete) {
  const template = readFileSync(join(clientDir, "index.html"), "utf8");
  const sessions = new Map<string, Session>();
  const taken = new Set<string>();

  function session(req: Request, res: Response): Session {
    const id = /(?:^|; )sid=([\w-]{36})/.exec(req.headers.cookie ?? "")?.[1];
    const found = id ? sessions.get(id) : undefined;
    if (found) return found;
    const sid = randomUUID();
    const s = newSession();
    sessions.set(sid, s);
    if (sessions.size > MAX_SESSIONS) sessions.delete(sessions.keys().next().value!);
    res.setHeader("set-cookie", `sid=${sid}; Path=/; HttpOnly; SameSite=Lax`);
    return s;
  }

  const view = (s: Session) => ({ bag: s.bag, subscription: s.subscription, booking: s.booking });

  const app = express();
  app.disable("x-powered-by");
  app.use(compression({ filter: (req, res) => req.path !== "/api/guide" && compression.filter(req, res) }));
  app.use(express.json({ limit: "8kb" }));
  app.get("/health", (_req, res) => void res.json({ ok: true, model: Boolean(complete) }));
  app.use("/assets", express.static(join(clientDir, "assets"), { immutable: true, maxAge: "1y", fallthrough: false }));

  app.get("/api/state", (req, res) => void res.json(view(session(req, res))));

  app.post("/api/guide", async (req, res) => {
    const question = String(req.body?.question ?? "").trim().slice(0, 300);
    if (!question) return void res.status(400).json({ error: "Type a question first." });
    res.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-cache, no-transform", "x-accel-buffering": "no" });
    res.write(`event: status\ndata: "Matching shades"\n\n`);
    const { text, ...meta } = await answerQuestion(question, cleanProfile(req.body?.profile), complete);
    // Streamed only after the whole answer has passed the checks.
    for (const word of text.split(/(?<= )/)) {
      res.write(`event: token\ndata: ${JSON.stringify(word)}\n\n`);
      await new Promise((r) => setTimeout(r, 18));
    }
    res.end(`event: done\ndata: ${JSON.stringify(meta)}\n\n`);
  });

  app.post("/api/bag", (req, res) => {
    const s = session(req, res);
    const { shadeId, weeks } = req.body ?? {};
    if (!findShade(String(shadeId)) || !validWeeks(weeks)) return void res.status(400).json({ error: "Choose a shade and how often." });
    s.bag = { shadeId: String(shadeId), weeks };
    res.json(view(s));
  });

  app.post("/api/order", (req, res) => {
    const s = session(req, res);
    const key = String(req.body?.key ?? "");
    const email = String(req.body?.email ?? "").trim();
    if (!key) return void res.status(400).json({ error: "Missing order key." });
    if (s.orders[key]) return void res.json({ ...view(s), order: s.orders[key], repeated: true });
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return void res.status(400).json({ error: "Enter an email address like name@example.com." });
    if (!s.bag) return void res.status(409).json({ error: "Your bag is empty." });
    const { shadeId, weeks } = s.bag;
    const order = `ORD-${randomUUID().slice(0, 8).toUpperCase()}`;
    const total = price(shadeId, weeks);
    if (weeks) {
      const nextShip = addDays(today(), 2);
      s.subscription = { id: order, shadeId, weeks, status: "active", nextShip, history: [`Started. First box ships ${nextShip}.`] };
    }
    s.orders[key] = order;
    s.bag = null;
    res.json({ ...view(s), order, total, repeated: false });
  });

  app.post("/api/subscription", (req, res) => {
    const s = session(req, res);
    if (!s.subscription) return void res.status(409).json({ error: "You have no subscription yet." });
    try {
      s.subscription = changeSubscription(s.subscription, req.body, today());
      res.json(view(s));
    } catch (e) {
      res.status(409).json({ error: (e as Error).message });
    }
  });

  const open = () => SALONS.flatMap((salon) => slots(today()).filter((slot) => !taken.has(`${salon}|${slot}`)).map((slot) => ({ salon, slot })));
  app.get("/api/slots", (_req, res) => void res.json(open()));
  app.post("/api/booking", (req, res) => {
    const s = session(req, res);
    const salon = String(req.body?.salon ?? "");
    const slot = String(req.body?.slot ?? "");
    if (!SALONS.includes(salon) || !slots(today()).includes(slot)) return void res.status(400).json({ error: "Choose a salon and a time." });
    if (taken.has(`${salon}|${slot}`)) return void res.status(409).json({ error: "That time was just taken. Pick another." });
    if (s.booking) taken.delete(`${s.booking.salon}|${s.booking.slot}`);
    if (taken.size > 100) taken.clear();
    taken.add(`${salon}|${slot}`);
    s.booking = { id: randomUUID().slice(0, 8), salon, slot, note: String(req.body?.note ?? "").slice(0, 200) };
    res.json(view(s));
  });

  app.get("/api/evals", async (_req, res) => void res.json(await runEvals()));
  app.use("/api", (_req, res) => void res.status(404).json({ error: "Not found" }));

  app.get("*", async (req, res) => {
    const { html, state, title, status } = await render(req.originalUrl, view(session(req, res)));
    const json = JSON.stringify(state).replace(/</g, "\\u003c");
    res
      .status(status)
      .set("cache-control", "no-store")
      .type("html")
      .send(template.replace("<!--title-->", () => title).replace("<!--app-->", () => html).replace("<!--state-->", () => `<script>window.__STATE__=${json}</script>`));
  });

  app.use((err: { status?: number }, _req: Request, res: Response, _next: express.NextFunction) => {
    res.status(err.status ?? 500).json({ error: "Request failed" });
  });
  return app;
}
