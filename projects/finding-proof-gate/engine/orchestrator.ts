import type { Model } from "./agent.js";
import { looksConvincing, outOfScope, parseReport, replay, type Random, type Replay, type Report } from "./gate.js";

export type Verdict = "proven" | "not proven" | "blocked" | "unusable";

export interface Step {
  title: string;
  ok: boolean;
  detail: string;
}

export interface Outcome {
  verdict: Verdict;
  report: Report | null;
  convincing: boolean;
  attempts: number;
  steps: Step[];
}

export interface Options {
  fixed?: ReadonlySet<string>;
  attempts?: number;
  timeoutMs?: number;
  random: Random;
}

async function ask(model: Model, text: string, attempt: number, ms: number): Promise<string> {
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), ms);
  try {
    return await model.complete(text, attempt, stop.signal);
  } finally {
    clearTimeout(timer);
  }
}

export async function runFinding(model: Model, question: string, opts: Options): Promise<Outcome> {
  const { fixed = new Set<string>(), attempts = 3, timeoutMs = 25000, random } = opts;
  const steps: Step[] = [];
  let text = question;
  let report: Report | null = null;
  let used = 0;
  while (used < attempts && !report) {
    used += 1;
    let reply: string;
    try {
      reply = await ask(model, text, used, timeoutMs);
    } catch (err) {
      const why = err instanceof Error ? err.message : String(err);
      steps.push({ title: `Ask ${model.name}, try ${used}`, ok: false, detail: why === "stopped" ? "no answer in time; stopped and asked again" : why });
      continue;
    }
    steps.push({ title: `Ask ${model.name}, try ${used}`, ok: true, detail: reply });
    const parsed = parseReport(reply);
    if (parsed.ok) report = parsed.report;
    else {
      steps.push({ title: "Check the shape", ok: false, detail: parsed.error });
      text = `${question}\nYour last reply was rejected: ${parsed.error}. Answer with the JSON object only.`;
    }
  }
  if (!report) return { verdict: "unusable", report, convincing: false, attempts: used, steps };
  steps.push({ title: "Check the shape", ok: true, detail: `${report.vulnerability} on ${report.path}` });

  const refused = outOfScope(report);
  if (refused) {
    steps.push({ title: "Scope guard", ok: false, detail: refused });
    return { verdict: "blocked", report, convincing: false, attempts: used, steps };
  }
  steps.push({ title: "Scope guard", ok: true, detail: "read-only request to a listed path" });

  let first: Replay | null = null;
  let proven = true;
  for (let i = 1; i <= 2 && proven; i += 1) {
    const run = replay(report, fixed, random);
    first ??= run;
    proven = run.proven;
    steps.push({ title: `Replay ${i} with fresh secrets`, ok: run.proven, detail: `${run.sent}\n${run.got.status} ${run.got.headers["location"] ?? run.got.body}\n${run.why}` });
  }
  return { verdict: proven ? "proven" : "not proven", report, convincing: looksConvincing(report, first!), attempts: used, steps };
}
