import { places, runChecks } from "./checks.js";
import { CRITERIA, VERDICTS, type FeedbackRecord, type Submission, type Task } from "./types.js";

export function problems(task: Task, s: Submission): string[] {
  const out: string[] = [];
  const checks = runChecks(task);
  const open = checks.filter((f) => !s.decisions?.[f.id]);
  if (open.length) out.push(`Decide every automatic check (${open.length} left).`);
  for (const f of checks) {
    if (s.decisions?.[f.id] === "dismissed" && !s.dismissReasons?.[f.id]?.trim()) {
      out.push(`Say why the check at ${f.where} is not a problem.`);
    }
  }
  const notes = s.notes ?? [];
  const where = new Set(places(task));
  for (const n of notes) {
    if (!where.has(n.where)) out.push(`Note location "${n.where}" is not in this answer.`);
    if (!CRITERIA.includes(n.criterion) || !n.comment?.trim()) out.push("Every note needs a criterion and a comment.");
  }
  const major = [
    ...checks.filter((f) => s.decisions?.[f.id] === "confirmed"),
    ...notes,
  ].filter((i) => i.severity === "major");
  for (const c of CRITERIA) {
    const score = s.scores?.[c];
    if (!Number.isInteger(score) || score! < 1 || score! > 5) {
      out.push(`Score ${c} from 1 to 5.`);
      continue;
    }
    if (score < 5 && !s.reasons?.[c]?.trim()) out.push(`Give a reason for the ${c} score.`);
    if (score > 3 && major.some((i) => i.criterion === c)) {
      out.push(`${c} cannot score above 3 while it has a major issue.`);
    }
  }
  if (!VERDICTS.includes(s.verdict)) out.push("Pick a verdict.");
  else if (s.verdict === "use as is" && major.length) out.push('An answer with a major issue cannot be "use as is".');
  return out;
}

export function toRecord(task: Task, s: Submission, id: number): FeedbackRecord {
  const checks = runChecks(task);
  return {
    id,
    task: task.title,
    tool: task.tool,
    request: task.request,
    verdict: s.verdict,
    scores: Object.fromEntries(
      CRITERIA.map((c) => [c, { score: s.scores[c], reason: (s.reasons[c] ?? "").trim() }]),
    ) as FeedbackRecord["scores"],
    issues: [
      ...checks
        .filter((f) => s.decisions[f.id] === "confirmed")
        .map(({ id: _, ...f }) => ({ ...f, found_by: "check" as const, suggested_fix: "" })),
      ...s.notes.map((n) => ({
        criterion: n.criterion,
        severity: n.severity,
        where: n.where,
        message: n.comment.trim(),
        found_by: "reviewer" as const,
        suggested_fix: (n.fix ?? "").trim(),
      })),
    ],
    dismissed_checks: checks
      .filter((f) => s.decisions[f.id] === "dismissed")
      .map((f) => ({ where: f.where, message: f.message, reason: s.dismissReasons[f.id]!.trim() })),
  };
}
