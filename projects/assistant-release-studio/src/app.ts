import express from "express";
import { DEFAULT_CONFIG, normalize, respond, rewriteProblem, SCENARIOS, scorecard, SOURCE_TEXT } from "./engine.ts";
import { chat } from "./llm.ts";

export type Chat = typeof chat;

export function createApp(publicDir: string, llm: Chat = chat) {
  const app = express();
  app.disable("x-powered-by");
  app.set("trust proxy", true);
  app.get("/health", (_req, res) => void res.json({ status: "ok" }));
  app.use(express.json({ limit: "16kb" }));

  app.get("/api/bootstrap", (_req, res) => void res.json({ config: DEFAULT_CONFIG, scenarios: SCENARIOS, sources: SOURCE_TEXT }));
  app.post("/api/scorecard", (req, res) => void res.json(scorecard(normalize(req.body?.config))));

  app.post("/api/rewrite", async (req, res) => {
    const scenario = SCENARIOS.find((s) => s.id === req.body?.scenario);
    if (!scenario) return void res.status(400).json({ error: "unknown scenario" });
    const cfg = normalize(req.body?.config);
    const checked = respond(cfg, scenario).reply;
    const reply = await llm(
      `You reword a shop assistant's approved reply in a ${cfg.voice} voice. Keep every fact and number. Add nothing. Reply with the rewording only.`,
      checked,
      req.ip ?? "",
      120,
    );
    if (!reply) return void res.json({ text: checked, source: "checked reply (model unavailable)", rejected: null });
    const rejected = rewriteProblem(checked, reply.text);
    res.json(rejected ? { text: checked, source: "checked reply", rejected } : { text: reply.text, source: reply.label, rejected: null });
  });

  app.use(express.static(publicDir));
  return app;
}
