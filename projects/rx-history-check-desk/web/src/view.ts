import type { Level, Sentence } from "./types";

export const LEVEL: Record<Level, string> = { high: "High risk", review: "Needs review", clear: "No findings" };

export const supported = (sentences: Sentence[]) =>
  sentences.filter((s) => s.ok).map(({ text, cites }) => ({ text, cites }));

export const flaggedFills = (findings: { fills: number[] }[]) => new Set(findings.flatMap((f) => f.fills));
