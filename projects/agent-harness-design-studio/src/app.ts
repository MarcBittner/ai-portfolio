import express, { type Request, type Response } from "express";
import { AUTONOMY, CHANNELS, DEFAULT_CONFIG, flowFor, normalizeConfig, TOOLS, TONES } from "./harness.ts";
import { runEval, SCENARIOS } from "./evals.ts";
import { LIBRARY, lintScreen, reviewAndFix, SAMPLE_SUBMISSION } from "./library.ts";
import { assistCopy, composePrototype, SAMPLE_BRIEFS, type Chat } from "./prototype.ts";
import type { SubmittedElement, SubmittedScreen } from "./types.ts";

function cleanSubmission(raw: any): SubmittedScreen {
  const elements: SubmittedElement[] = Array.isArray(raw?.elements)
    ? raw.elements.slice(0, 60).map((e: any, i: number) => ({
        id: String(e?.id ?? `e${i + 1}`).slice(0, 32),
        component: String(e?.component ?? "").slice(0, 40),
        label: e?.label === undefined ? undefined : String(e.label).slice(0, 80),
        text: e?.text === undefined ? undefined : String(e.text).slice(0, 160),
        props: e?.props && typeof e.props === "object" ? Object.fromEntries(Object.entries(e.props).slice(0, 12).map(([k, v]) => [String(k).slice(0, 30), String(v).slice(0, 80)])) : undefined,
        style: e?.style && typeof e.style === "object"
          ? {
              color: typeof e.style.color === "string" ? e.style.color.slice(0, 20) : undefined,
              background: typeof e.style.background === "string" ? e.style.background.slice(0, 20) : undefined,
              fontSize: typeof e.style.fontSize === "number" ? e.style.fontSize : undefined,
              padding: typeof e.style.padding === "number" ? e.style.padding : undefined,
              radius: typeof e.style.radius === "number" ? e.style.radius : undefined,
            }
          : undefined,
        focusVisible: e?.focusVisible === true,
      }))
    : [];
  return {
    name: String(raw?.name ?? "Untitled screen").slice(0, 100),
    builtBy: raw?.builtBy === "engineer" ? "engineer" : "ai",
    elements,
    states: { loading: raw?.states?.loading === true, empty: raw?.states?.empty === true, error: raw?.states?.error === true },
  };
}

export function createApp(publicDir: string, llm?: Chat) {
  const app = express();
  app.disable("x-powered-by");
  app.set("trust proxy", true);
  app.get("/health", (_req, res) => void res.json({ status: "ok" }));
  app.use(express.json({ limit: "64kb" }));

  const wrap = (fn: (req: Request, res: Response) => Promise<unknown> | unknown) => async (req: Request, res: Response) => {
    try {
      await fn(req, res);
    } catch (e) {
      res.status(400).json({ error: (e as Error).message });
    }
  };

  app.get("/api/bootstrap", (_req, res) => {
    res.json({
      config: DEFAULT_CONFIG,
      tools: TOOLS,
      channels: CHANNELS,
      autonomy: AUTONOMY,
      tones: TONES,
      scenarios: SCENARIOS,
      library: LIBRARY,
      sampleBriefs: SAMPLE_BRIEFS,
      sampleSubmission: SAMPLE_SUBMISSION,
      modelConfigured: Boolean(process.env.LLM_GATEWAY_URL) || Boolean(llm),
    });
  });

  app.post("/api/flow", wrap((req, res) => {
    res.json({ flow: flowFor(normalizeConfig(req.body?.config)) });
  }));

  app.post("/api/eval", wrap((req, res) => {
    res.json({ run: runEval(normalizeConfig(req.body?.config)) });
  }));

  app.post("/api/prototype", wrap((req, res) => {
    res.json({ spec: composePrototype(String(req.body?.brief ?? "")) });
  }));

  app.post("/api/copy", wrap(async (req, res) => {
    const copy = await assistCopy(String(req.body?.brief ?? ""), llm, req.ip ?? "");
    res.json({ copy });
  }));

  app.post("/api/review", wrap((req, res) => {
    const screen = cleanSubmission(req.body?.screen);
    res.json({ lint: lintScreen(screen) });
  }));

  app.post("/api/review/fix", wrap((req, res) => {
    const screen = cleanSubmission(req.body?.screen);
    res.json({ review: reviewAndFix(screen) });
  }));

  app.use(express.static(publicDir));
  return app;
}
