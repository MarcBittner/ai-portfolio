import { ROLE_LABEL, type Board } from "./domain.js";
import { missingFor, nextStage } from "./lifecycle.js";
import { sequence } from "./plan.js";

/** The BACKLOG.md that lives in the repository, so product, growth, delivery and engineering read the same file. */
export function toMarkdown(board: Board): string {
  const { order, commitments } = sequence(board);
  const items = new Map(board.items.map((i) => [i.id, i]));
  const rows = order.map((p, n) => {
    const item = items.get(p.id)!;
    const next = nextStage(item);
    const gap = next ? missingFor(board, item, next).join("; ") || `ready for ${next}` : "fielded";
    return `| ${n + 1} | ${p.title} | ${item.stage} | ${p.points} | ${p.startWeek}-${p.finishWeek} | ${p.heardFrom.map((r) => ROLE_LABEL[r]).join(", ")} | ${[gap, ...p.warnings].join("; ")} |`;
  });
  const promised = commitments.map(
    (c) => `- ${c.label}: due week ${c.dueWeek}, lands week ${c.finishWeek} (${c.onTime ? "on time" : "AT RISK"})`,
  );
  return [
    `# Backlog: ${board.product}`,
    "",
    `Capacity: ${board.pointsPerWeek} points a week. Order: commitments and their dependencies, then value per point.`,
    "",
    "## Commitments",
    ...promised,
    "",
    "## Sequence",
    "| # | Item | Stage | Points | Weeks | Heard from | Next gate |",
    "|---|------|-------|--------|-------|------------|-----------|",
    ...rows,
    "",
  ].join("\n");
}
