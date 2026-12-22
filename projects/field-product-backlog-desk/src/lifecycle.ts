import { STAGES, type Board, type Item, type Role, type Stage } from "./domain.js";

/** What must be true before an item may enter each stage. */
export function missingFor(board: Board, item: Item, target: Stage): string[] {
  const roles = new Set<Role>(board.observations.filter((o) => item.observationIds.includes(o.id)).map((o) => o.role));
  const e = item.evidence;
  const need = (ok: unknown, what: string) => (ok ? [] : [what]);
  switch (target) {
    case "concept":
      return [];
    case "spec":
      return need(roles.has("end_user") || roles.has("authorizing_official"), "something heard from an end user (or a requirement from the authorizing official)");
    case "prototype":
      return need(e.acceptance?.trim(), "a written acceptance test");
    case "build":
      return need(e.userTrial?.trim(), "a note from a user who tried the prototype");
    case "demo":
      return need(e.offlineEval?.trim(), "an evaluation run with the network off");
    case "production":
      return [
        ...need(roles.has("buyer") || roles.has("mission_owner"), "a mission owner or buyer who wants it fielded"),
        ...need(e.authorization?.trim(), "the authorizing official's recorded decision"),
      ];
    case "iteration":
      return need(e.fieldFeedback?.trim(), "feedback from the fielded version");
  }
}

export function nextStage(item: Item): Stage | undefined {
  return STAGES[STAGES.indexOf(item.stage) + 1];
}

export function advance(board: Board, itemId: string): { ok: boolean; stage: Stage; missing: string[] } {
  const item = board.items.find((i) => i.id === itemId);
  if (!item) throw new Error(`unknown item ${itemId}`);
  const target = nextStage(item);
  if (!target) return { ok: false, stage: item.stage, missing: ["already at the last stage"] };
  const missing = missingFor(board, item, target);
  return missing.length ? { ok: false, stage: item.stage, missing } : { ok: true, stage: target, missing };
}

export const EVIDENCE_FOR: Partial<Record<Stage, keyof Item["evidence"]>> = {
  prototype: "acceptance",
  build: "userTrial",
  demo: "offlineEval",
  production: "authorization",
  iteration: "fieldFeedback",
};
