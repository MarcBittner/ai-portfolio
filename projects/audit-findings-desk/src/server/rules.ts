export const LEVELS = ["low", "medium", "high", "critical"] as const;
export type Level = (typeof LEVELS)[number];
export type Likelihood = "low" | "medium" | "high";
export type Status = "draft" | "in_review" | "published" | "fix_submitted" | "resolved";
export type Role = "researcher" | "reviewer" | "client";
export type Action = "submit" | "return" | "publish" | "submit_fix" | "retest_pass" | "retest_fail";

export function severity(impact: Level, likelihood: Likelihood): Level {
  const shift = likelihood === "high" ? 0 : likelihood === "medium" ? -1 : -2;
  const i = LEVELS.indexOf(impact);
  // A critical impact stays at least medium however unlikely.
  const floor = impact === "critical" ? 1 : 0;
  return LEVELS[Math.max(floor, i + shift)]!;
}

const MOVES: Record<Action, { from: Status; to: Status; role: Role }> = {
  submit: { from: "draft", to: "in_review", role: "researcher" },
  return: { from: "in_review", to: "draft", role: "reviewer" },
  publish: { from: "in_review", to: "published", role: "reviewer" },
  submit_fix: { from: "published", to: "fix_submitted", role: "client" },
  retest_pass: { from: "fix_submitted", to: "resolved", role: "researcher" },
  retest_fail: { from: "fix_submitted", to: "published", role: "researcher" },
};
export const ACTIONS = Object.keys(MOVES) as [Action, ...Action[]];
export const CLIENT_VISIBLE: Status[] = ["published", "fix_submitted", "resolved"];

export function move(action: Action, status: Status, actor: { id: number; role: Role }, authorId: number):
  { to: Status } | { error: string; code: 403 | 409 } {
  const m = MOVES[action];
  if (actor.role !== m.role) return { error: `Only a ${m.role} can do this`, code: 403 };
  if (action === "submit" && actor.id !== authorId) return { error: "Only the author can send this to review", code: 403 };
  if (action === "publish" && actor.id === authorId) return { error: "The author cannot publish their own finding", code: 403 };
  if (status !== m.from) return { error: `Finding is ${status}, not ${m.from}`, code: 409 };
  return { to: m.to };
}

export function allowedActions(status: Status, actor: { id: number; role: Role }, authorId: number): Action[] {
  return ACTIONS.filter((a) => "to" in move(a, status, actor, authorId));
}
