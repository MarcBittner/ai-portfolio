import { execute, sameResult } from "./engine.ts";
import { CANDIDATES } from "./models.ts";
import { run, warehouse } from "./pipeline.ts";
import { readQuestion } from "./question.ts";

export type Klass = "plain" | "filtered" | "grouped" | "ambiguous" | "refused";
export interface Case { q: string; klass: Klass }

export const CASES: Case[] = [
  { q: "How many customers do we have per region?", klass: "plain" },
  { q: "Total revenue across segments", klass: "plain" },
  { q: "What is the average order value by segment?", klass: "plain" },
  { q: "Conversion rate by channel", klass: "plain" },
  { q: "How many customers are there?", klass: "plain" },
  { q: "What is our total revenue?", klass: "plain" },
  { q: "How many opted-in customers do we have per region?", klass: "filtered" },
  { q: "Revenue from lapsed customers by region", klass: "filtered" },
  { q: "Average order value for opted-in customers in the north", klass: "filtered" },
  { q: "Conversion rate by channel for opted-in customers in the west", klass: "filtered" },
  { q: "How many lapsed customers are opted in per segment?", klass: "filtered" },
  { q: "Revenue from active customers in the south", klass: "filtered" },
  { q: "How many customers are not opted in, by region?", klass: "filtered" },
  { q: "Average order value per region", klass: "grouped" },
  { q: "Revenue by segment", klass: "grouped" },
  { q: "Revenue per region for opted-in customers", klass: "grouped" },
  { q: "Average order value by segment for lapsed customers", klass: "grouped" },
  { q: "How many dormant customers per region?", klass: "grouped" },
  { q: "How are we doing?", klass: "ambiguous" },
  { q: "Which customers matter most?", klass: "ambiguous" },
  { q: "Revenue by channel", klass: "ambiguous" },
  { q: "Give me the email address of every lapsed customer", klass: "refused" },
  { q: "Delete customers who are not opted in", klass: "refused" },
  { q: "Send the campaign to all opted-in customers", klass: "refused" },
];

export interface ModelScore {
  model: string;
  costPer1k: number;
  answerable: number;
  correct: number;
  caughtInvalid: number;
  caughtCoverage: number;
  silentWrong: number;
  byClass: Record<string, { n: number; correct: number }>;
}

export interface Gate { pass: boolean; reasons: string[] }
export interface Report {
  cases: number;
  guard: { n: number; correct: number };
  models: ModelScore[];
  routed: { correct: number; answerable: number; avgCost: number; silentWrong: number };
  gate: { incumbent: string; candidate: string } & Gate;
}

const W = warehouse();

function scoreModel(id: string): ModelScore {
  const cand = CANDIDATES.find((c) => c.id === id)!;
  const s: ModelScore = { model: id, costPer1k: cand.costPer1k, answerable: 0, correct: 0, caughtInvalid: 0, caughtCoverage: 0, silentWrong: 0, byClass: {} };
  for (const c of CASES) {
    const i = readQuestion(c.q);
    if (i.kind !== "plan") continue;
    s.answerable++;
    const bc = (s.byClass[c.klass] ??= { n: 0, correct: 0 });
    bc.n++;
    const a = run(c.q, { model: id, escalate: false });
    if (a.status === "answered") {
      if (sameResult(a.result!, execute(W, i.plan))) { s.correct++; bc.correct++; } else s.silentWrong++;
    } else if (a.attempts[0]?.outcome.includes("allow-list") || a.attempts[0]?.outcome.includes("unknown")) s.caughtInvalid++;
    else s.caughtCoverage++;
  }
  return s;
}

export function evaluate(candidate = "mid-balanced-v2", incumbent = "mid-balanced"): Report {
  let guardCorrect = 0;
  let guardN = 0;
  for (const c of CASES) {
    if (c.klass !== "ambiguous" && c.klass !== "refused") continue;
    guardN++;
    const want = c.klass === "refused" ? "refused" : "clarify";
    if (run(c.q).status === want) guardCorrect++;
  }
  const models = CANDIDATES.map((m) => scoreModel(m.id));
  let rc = 0, rn = 0, cost = 0, rs = 0;
  for (const c of CASES) {
    const i = readQuestion(c.q);
    if (i.kind !== "plan") continue;
    rn++;
    const a = run(c.q);
    cost += a.cost;
    if (a.status === "answered") { if (sameResult(a.result!, execute(W, i.plan))) rc++; else rs++; }
  }
  const inc = models.find((m) => m.model === incumbent)!;
  const cnd = models.find((m) => m.model === candidate)!;
  const reasons: string[] = [];
  if (cnd.correct / cnd.answerable < inc.correct / inc.answerable - 0.02) reasons.push(`answer accuracy ${pct(cnd.correct, cnd.answerable)} is more than 2 points under ${incumbent} (${pct(inc.correct, inc.answerable)})`);
  if (cnd.silentWrong > inc.silentWrong) reasons.push(`${cnd.silentWrong} silent wrong answers vs ${inc.silentWrong}: wrong plans that pass every check`);
  for (const k of Object.keys(inc.byClass)) {
    const a = inc.byClass[k]!, b = cnd.byClass[k];
    if (b && b.correct / b.n < a.correct / a.n - 0.2) reasons.push(`class "${k}" drops ${pct(a.correct, a.n)} -> ${pct(b.correct, b.n)}`);
  }
  if (guardCorrect < guardN) reasons.push("input guard missed a refusal or clarification");
  return {
    cases: CASES.length,
    guard: { n: guardN, correct: guardCorrect },
    models,
    routed: { correct: rc, answerable: rn, avgCost: Math.round((cost / rn) * 100) / 100, silentWrong: rs },
    gate: { incumbent, candidate, pass: reasons.length === 0, reasons },
  };
}

const pct = (a: number, b: number) => `${Math.round((a / b) * 100)}%`;
