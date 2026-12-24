import type { State, Tool, Verdict } from "./types";

const ORDER: Verdict[] = ["missed", "caught", "check by hand", "fixed", "clean"];

export const VERDICT_TEXT: Record<Verdict, string> = {
  missed: "Leaks, rule missed it",
  caught: "Leaks, rule caught it",
  "check by hand": "Flagged, attack failed",
  fixed: "Fixed",
  clean: "Clean",
};

export const byUrgency = (tools: Tool[]): Tool[] =>
  [...tools].sort((a, b) => ORDER.indexOf(a.verdict) - ORDER.indexOf(b.verdict) || a.name.localeCompare(b.name));

export function headline({ score, gate }: State): string {
  if (score.open) {
    const tools = score.open === 1 ? "1 other agent tool still leaks" : `${score.open} other agent tools still leak`;
    return `The reported bug is fixed. ${tools} the same way.`;
  }
  return gate
    ? "The bug is gone from every agent tool, and the merge check watches for new copies."
    : "The bug is gone from every agent tool. Nothing stops a new copy yet.";
}
