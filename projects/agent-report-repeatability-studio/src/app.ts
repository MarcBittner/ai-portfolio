import express from "express";
import { RULES } from "./checks.js";
import { findGoal, GOALS } from "./data.js";
import { evaluate, repeat } from "./evals.js";
import { liveModel, simulatedModel, type Model } from "./model.js";
import { orchestrate } from "./orchestrator.js";
import type { Rule, RuleId } from "./types.js";

const MAX_SESSIONS = 500;

export interface Config {
  webDir?: string;
  model?: Model;
  stepMs?: number;
}

export function modelFromEnv(env: NodeJS.ProcessEnv): Model {
  return env.LLM_BASE_URL && env.LLM_MODEL
    ? liveModel(env.LLM_BASE_URL, env.LLM_MODEL, env.LLM_API_KEY ?? "")
    : simulatedModel;
}

export function createApp({ webDir, model = simulatedModel, stepMs = 0 }: Config = {}) {
  const memory = new Map<string, Rule[]>();
  const app = express();
  app.use(express.json({ limit: "4kb" }));

  const session = (value: unknown) => (typeof value === "string" && /^[\w-]{8,64}$/.test(value) ? value : "shared");
  const rulesFor = (value: unknown) => memory.get(session(value)) ?? [];
  const remember = (value: unknown, rules: Rule[]) => {
    const key = session(value);
    memory.delete(key);
    memory.set(key, rules);
    if (memory.size > MAX_SESSIONS) memory.delete(memory.keys().next().value!);
  };

  app.get("/health", (_req, res) => {
    res.json({ ok: true });
  });
  app.get("/api/goals", (_req, res) => {
    res.json({ goals: GOALS, ruleLabels: RULES, writer: model.source });
  });
  app.get("/api/rules", (req, res) => {
    res.json(rulesFor(req.query.session));
  });
  app.post("/api/rules", (req, res) => {
    const id = req.body?.id as RuleId;
    if (!Object.hasOwn(RULES, id ?? "")) return void res.status(400).json({ error: "unknown rule" });
    const note = String(req.body?.note ?? "").slice(0, 200);
    remember(req.query.session, [...rulesFor(req.query.session).filter((r) => r.id !== id), { id, note }]);
    res.json(rulesFor(req.query.session));
  });
  app.delete("/api/rules/:id", (req, res) => {
    remember(req.query.session, rulesFor(req.query.session).filter((r) => r.id !== req.params.id));
    res.json(rulesFor(req.query.session));
  });

  app.get("/api/run", async (req, res) => {
    const goal = findGoal(String(req.query.goal));
    const seed = Number(req.query.seed);
    if (!goal || !Number.isInteger(seed)) return void res.status(400).json({ error: "goal and integer seed required" });
    res.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-cache", "x-accel-buffering": "no" });
    let closed = false;
    res.on("close", () => (closed = true));
    for await (const event of orchestrate(goal, { seed, rules: rulesFor(req.query.session), repair: true, model })) {
      if (closed) return;
      res.write(`data: ${JSON.stringify(event)}\n\n`);
      if (stepMs && event.type !== "done") await new Promise((r) => setTimeout(r, stepMs));
    }
    res.end();
  });

  // Repeat runs and the eval suite always use the simulated writer, so a visitor cannot spend model budget.
  app.get("/api/repeat", async (req, res) => {
    const goal = findGoal(String(req.query.goal));
    const seed = Number(req.query.seed);
    if (!goal || !Number.isInteger(seed)) return void res.status(400).json({ error: "goal and integer seed required" });
    res.json(await repeat(goal, rulesFor(req.query.session), 10, seed));
  });
  app.get("/api/eval", async (req, res) => {
    res.json(await evaluate(rulesFor(req.query.session)));
  });

  if (webDir) app.use(express.static(webDir));
  return app;
}
