import express, { type Request, type Response } from "express";
import { newSession, review, runBatch, trend, writeBatch, type Chat, type Session } from "./agent.ts";
import { BRAND, CHANNELS, HOOKS, type ChannelId } from "./brand.ts";
import { METRIC } from "./simulate.ts";

const MAX_SESSIONS = 500;

export function createApp(publicDir: string, llm?: Chat) {
  const sessions = new Map<string, Session>();
  const app = express();
  app.disable("x-powered-by");
  app.set("trust proxy", true);
  app.get("/health", (_req, res) => void res.json({ status: "ok" }));
  app.use(express.json({ limit: "4kb" }));

  const sid = (req: Request) => String(req.headers["x-session"] ?? "anon").slice(0, 64);
  const session = (req: Request): Session => {
    const id = sid(req);
    let s = sessions.get(id);
    if (s) sessions.delete(id);
    else s = newSession();
    sessions.set(id, s);
    if (sessions.size > MAX_SESSIONS) sessions.delete(sessions.keys().next().value!);
    return s;
  };
  const view = (s: Session) => ({
    batches: s.batches,
    lessons: s.lessons,
    log: s.log.slice(-80),
    trend: Object.fromEntries(CHANNELS.map((c) => [c.id, trend(s, c.id)])),
    modelConfigured: Boolean(process.env.LLM_GATEWAY_URL) || Boolean(llm),
  });
  const ch = (req: Request): ChannelId => {
    const c = String(req.body?.channel ?? "");
    if (!CHANNELS.some((x) => x.id === c)) throw new Error("unknown channel");
    return c as ChannelId;
  };
  const wrap = (fn: (req: Request, res: Response) => Promise<unknown> | unknown) => async (req: Request, res: Response) => {
    try {
      await fn(req, res);
    } catch (e) {
      res.status(400).json({ error: (e as Error).message });
    }
  };

  app.get("/api/brand", (_req, res) => void res.json({ brand: BRAND, channels: CHANNELS, hooks: HOOKS, metric: METRIC }));
  app.get("/api/state", (req, res) => void res.json(view(session(req))));
  app.post(
    "/api/write",
    wrap(async (req, res) => {
      const s = session(req);
      await writeBatch(s, ch(req), { useModel: !req.body?.fast, visitor: req.ip ?? "", llm });
      res.json(view(s));
    }),
  );
  app.post(
    "/api/run",
    wrap((req, res) => {
      const s = session(req);
      runBatch(s, ch(req));
      res.json(view(s));
    }),
  );
  app.post(
    "/api/review",
    wrap((req, res) => {
      const s = session(req);
      const status = req.body?.status === "approved" ? "approved" : "rejected";
      review(s, String(req.body?.id ?? ""), status);
      res.json(view(s));
    }),
  );
  app.post(
    "/api/auto",
    wrap(async (req, res) => {
      const s = session(req);
      const c = ch(req);
      for (let i = 0; i < 3; i++) {
        await writeBatch(s, c, { useModel: false, visitor: req.ip ?? "", llm });
        runBatch(s, c);
        for (const l of s.lessons) if (l.channel === c && l.status === "proposed") review(s, l.id, "approved");
      }
      res.json(view(s));
    }),
  );
  app.post("/api/reset", (req, res) => {
    sessions.set(sid(req), newSession());
    res.json(view(sessions.get(sid(req))!));
  });
  app.use(express.static(publicDir));
  return app;
}
