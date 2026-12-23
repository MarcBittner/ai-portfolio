import express, { type NextFunction, type Request, type Response } from "express";
import { join } from "node:path";
import type { DataSource } from "typeorm";
import { BLOCKERS, DAYS_LEFT, IMPORT_BLOCKER } from "./data";
import { DecisionRow } from "./db";
import { runTrial } from "./importTrial";
import { plan, rank } from "./plan";
import type { Decision, State, Strategy } from "./types";

const STRATEGIES: Strategy[] = ["cleanup", "check-first", "unique-key"];

export function createApp(db: DataSource) {
  const app = express();
  app.use(express.json({ limit: "8kb" }));
  app.use(express.static(join(__dirname, "..", "..", "public")));

  const rows = () => db.getRepository(DecisionRow);

  const state = async (): Promise<State> => {
    const decisions: Decision[] = (await rows().find({ order: { at: "ASC" } })).map((r) => ({ ...r, at: r.at.toISOString() }));
    const open = BLOCKERS.filter((b) => !decisions.some((d) => d.blockerId === b.id));
    return { daysLeft: DAYS_LEFT, queue: rank(open), decisions, plan: plan(decisions) };
  };

  app.get("/health", async (_req, res) => {
    await db.query("select 1");
    res.json({ ok: true });
  });

  app.get("/api/blockers", (_req, res) => res.json(BLOCKERS));
  app.get("/api/state", async (_req, res) => res.json(await state()));

  app.post("/api/import-trial", async (req, res) => {
    const strategy = req.body?.strategy as Strategy;
    if (!STRATEGIES.includes(strategy)) return void res.status(422).json({ error: "Unknown fix to test." });
    res.json(await runTrial(db, strategy));
  });

  app.post("/api/decisions", async (req, res) => {
    const { blockerId, optionId, reason } = req.body ?? {};
    const blocker = BLOCKERS.find((b) => b.id === blockerId);
    const option = blocker?.options.find((o) => o.id === optionId);
    if (!blocker || !option) return void res.status(422).json({ error: "Pick one of the options for this blocker." });
    const why = typeof reason === "string" ? reason.trim().slice(0, 500) : "";
    if (why.length < 15) return void res.status(422).json({ error: "Write why, in at least 15 characters. The team reads this later." });

    let evidence = "";
    if (blocker.id === IMPORT_BLOCKER) {
      const trial = await runTrial(db, option.id as Strategy);
      evidence = `Retry test on Postgres: ${trial.duplicates} duplicate transactions from ${trial.delivered} delivered.`;
    }
    try {
      await rows().insert({ blockerId: blocker.id, optionId: option.id, reason: why, evidence });
    } catch (error) {
      if ((error as { code?: string }).code === "23505") return void res.status(409).json({ error: "Already decided. Reset to decide again." });
      throw error;
    }
    res.status(201).json(await state());
  });

  app.post("/api/reset", async (_req, res) => {
    await rows().clear();
    res.json(await state());
  });

  app.use((error: Error & { status?: number }, _req: Request, res: Response, _next: NextFunction) => {
    if (error.status && error.status < 500) return void res.status(error.status).json({ error: "The request could not be read." });
    console.error(error);
    res.status(500).json({ error: "Something went wrong on the server." });
  });
  return app;
}
