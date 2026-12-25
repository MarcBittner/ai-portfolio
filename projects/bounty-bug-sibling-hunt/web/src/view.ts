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

export type Step = "widen" | "fix" | "gate" | "pulls" | "done";

export function nextStep({ score, rule, tools, gate, pulls }: State): Step {
  if (score.caught < score.known || !rule.knows_report) return "widen";
  if (tools.some((t) => t.verdict === "caught")) return "fix";
  if (!gate) return "gate";
  return pulls.some((p) => p.verdict === "blocked") ? "pulls" : "done";
}

export const STEP_TEXT: Record<Step, string> = {
  widen: "Next: widen the rule until it catches the copies it misses.",
  fix: "Next: fix the leaks the rule has caught.",
  gate: "Next: turn on the merge check, so a pull request the rule flags cannot merge.",
  pulls: "Next: push the safe read to the blocked pull requests below.",
  done: "Done. No attack gets through, and no pull request is blocked.",
};

export function headline({ score, gate, tools }: State): string {
  if (score.open) {
    const tools = score.open === 1 ? "1 other agent tool still leaks" : `${score.open} other agent tools still leak`;
    return `The reported bug is fixed. ${tools} the same way.`;
  }
  return gate
    ? `The attack fails on all ${tools.length} agent tools, and the merge check looks for new copies.`
    : `The attack fails on all ${tools.length} agent tools. Nothing stops a new copy yet.`;
}
