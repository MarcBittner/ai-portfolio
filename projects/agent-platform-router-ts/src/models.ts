import type { ModelProfile, Objective, TaskClass } from "./types.ts";

export const PROFILES: ModelProfile[] = [
  {
    id: "small-fast",
    label: "Small CPU model (short answers)",
    usdPerMTokIn: 0.05,
    usdPerMTokOut: 0.1,
    typicalMs: 900,
    quality: { classify: 0.86, summarize: 0.6, reason: 0.4 },
    backend: "gateway",
  },
  {
    id: "mid-balanced",
    label: "Mid-size hosted model",
    usdPerMTokIn: 0.4,
    usdPerMTokOut: 1.2,
    typicalMs: 2500,
    quality: { classify: 0.9, summarize: 0.84, reason: 0.7 },
    backend: "gateway",
  },
  {
    id: "large-quality",
    label: "Large hosted model",
    usdPerMTokIn: 3,
    usdPerMTokOut: 15,
    typicalMs: 5500,
    quality: { classify: 0.94, summarize: 0.92, reason: 0.9 },
    backend: "gateway",
  },
  {
    id: "bedrock-claude",
    label: "AWS Bedrock (provider flag)",
    usdPerMTokIn: 0.25,
    usdPerMTokOut: 1.25,
    typicalMs: 1800,
    quality: { classify: 0.92, summarize: 0.88, reason: 0.82 },
    backend: "bedrock",
  },
  {
    id: "offline-template",
    label: "Offline template (last resort)",
    usdPerMTokIn: 0,
    usdPerMTokOut: 0,
    typicalMs: 5,
    quality: { classify: 0.3, summarize: 0.2, reason: 0.1 },
    backend: "offline",
  },
];

export function classifyTask(prompt: string): TaskClass {
  const p = prompt.toLowerCase();
  if (/\b(classify|categor|label|triage|which team|sentiment)\b/.test(p)) return "classify";
  if (/\b(summari[sz]e|tl;dr|recap|condense)\b/.test(p)) return "summarize";
  return "reason";
}

export function scoreModel(m: ModelProfile, task: TaskClass, objective: Objective, tokens: number): number {
  const cost = (tokens * m.usdPerMTokIn + tokens * m.usdPerMTokOut) / 1e6;
  const q = m.quality[task];
  const costTerm = 1 / (1 + cost * 20000);
  const latTerm = 1 / (1 + m.typicalMs / 1500);
  if (objective === "quality") return 0.8 * q + 0.1 * costTerm + 0.1 * latTerm;
  if (objective === "latency") return 0.35 * q + 0.15 * costTerm + 0.5 * latTerm;
  return 0.35 * q + 0.55 * costTerm + 0.1 * latTerm;
}

export function rank(
  models: ModelProfile[],
  task: TaskClass,
  objective: Objective,
  tokens: number,
): { model: string; score: number }[] {
  const scored = (list: ModelProfile[]) =>
    list
      .map((m) => ({ model: m.id, score: Math.round(scoreModel(m, task, objective, tokens) * 1000) / 1000 }))
      .sort((a, b) => b.score - a.score);
  return [...scored(models.filter((m) => m.backend !== "offline")), ...scored(models.filter((m) => m.backend === "offline"))];
}

export function costUsd(m: ModelProfile, inTokens: number, outTokens: number): number {
  return (inTokens * m.usdPerMTokIn + outTokens * m.usdPerMTokOut) / 1e6;
}

export function estimateTokens(text: string): number {
  return Math.max(1, Math.ceil(text.length / 4));
}
