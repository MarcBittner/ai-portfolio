import type { Options, Result } from "./types.ts";

export const defaults = (): Options => ({
  answers: {}, inserts: {}, fix: "", skip: {},
  sessionHelpers: ["getSession", "getServerSession", "auth", "getUser", "getCurrentUser", "currentUser", "requireUser", "requireSession", "verifySession"],
});

/** Both the first screen and the note read these numbers. */
export function count(result: Result): void {
  const states = [...result.objects.flatMap((o) => Object.values(o.cells).map((cell) => cell.state)), ...result.queries.map((q) => q.state)];
  result.counts = {
    tried: states.filter((s) => s === "apart" || s === "reached" || s === "nobody").length,
    unchecked: states.filter((s) => s === "unchecked" || s === "unread").length,
    reached: result.findings.length,
  };
}
