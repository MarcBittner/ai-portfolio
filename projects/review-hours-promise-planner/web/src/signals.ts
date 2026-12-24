import { type Bar, hours, type Plan, type Review } from "./model";

export type SignalKind = "fast-read" | "carries" | "missing-evidence" | "no-reviews";
export interface Signal {
  person: string; kind: SignalKind; values: Record<string, number>;
  /** what the numbers say, an innocent reading of them, and what to ask */
  fact: string; other: string; ask: string;
}
/** Below this many reviews a person's pace says nothing. */
export const MIN_REVIEWS = 3;
const FAST = 1.5, HEAVY_SHARE = 0.4;

export const pace = (r: Pick<Review, "lines" | "minutes">): number => Math.round((r.lines / r.minutes) * 60);
export const tooFast = (r: Review, bar: Bar): boolean => pace(r) > bar[r.risk] * FAST;

const s = (n: number) => (n === 1 ? "" : "s");

export function signals(plan: Plan): Signal[] {
  const out: Signal[] = [];
  const total = plan.reviews.reduce((n, r) => n + r.minutes, 0);
  for (const p of plan.people) {
    const mine = plan.reviews.filter((r) => r.reviewer === p.id);
    const minutes = mine.reduce((n, r) => n + r.minutes, 0);
    const fast = mine.filter((r) => tooFast(r, plan.bar));
    if (mine.length >= MIN_REVIEWS && fast.length >= 2) {
      const lines = fast.reduce((n, r) => n + r.lines, 0), spent = fast.reduce((n, r) => n + r.minutes, 0);
      const escaped = fast.filter((r) => r.escaped).length;
      out.push({
        person: p.id, kind: "fast-read",
        values: { reviews: fast.length, lines, minutes: spent, escaped },
        fact: `${fast.length} reviews covered ${lines} lines in ${spent} minutes, well above the team's pace${escaped ? `; ${escaped} let a bug through` : ""}.`,
        other: "Could also be generated files, or changes the two of them had already read together.",
        ask: "What did you check in those reviews, and what did you leave to the tests?",
      });
    }
    const share = total ? minutes / total : 0;
    if (mine.length >= MIN_REVIEWS && share > HEAVY_SHARE) {
      const pct = Math.round(share * 100);
      out.push({
        person: p.id, kind: "carries", values: { share: pct, reviews: mine.length, minutes },
        fact: `Did ${pct}% of the team's review time last week: ${hours(minutes)} over ${mine.length} reviews.`,
        other: "Could also be one unusual week, or work they chose to stay close to.",
        ask: "Which of these reviews could someone else have done, and what would they need to know first?",
      });
    }
    const open = plan.changes.filter((c) => c.author === p.id && c.missing.length);
    const pieces = open.reduce((n, c) => n + c.missing.length, 0);
    if (pieces >= 2) {
      out.push({
        person: p.id, kind: "missing-evidence", values: { changes: open.length, pieces },
        fact: `${open.length} open change${s(open.length)} (${open.map((c) => `#${c.id}`).join(", ")}) arrived with ${pieces} pieces of evidence missing.`,
        other: "Could also be a change opened early to get a second opinion.",
        ask: "How do you decide that the agent's work is ready for someone else to read?",
      });
    }
    if (plan.reviews.length >= MIN_REVIEWS && !mine.length && p.minutes > 0) {
      const wrote = plan.changes.filter((c) => c.author === p.id).length;
      out.push({
        person: p.id, kind: "no-reviews", values: { reviews: 0, changes: wrote },
        fact: `Reviewed nothing last week and has ${wrote} change${s(wrote)} open.`,
        other: "Could also be that nobody asked, or that they may not approve anywhere yet.",
        ask: "Which part of the system would you like to be able to approve next?",
      });
    }
  }
  return out;
}
