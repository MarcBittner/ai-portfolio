import { HANDLERS } from "./handlers.js";
import { lint, TICKETS, type Finding, type Ticket } from "./ticket.js";
import { verifyAll, type CriterionResult } from "./verify.js";

type Worker = { name: string; owns: string[]; rounds: string[][] };

const PLANS: Record<string, Worker[]> = {
  "subscription-checkout": [
    { name: "pricing-agent", owns: ["c1", "c2", "c3"], rounds: [["duplicate-as-400", "coupon-float", "leaks-margin"], []] },
    { name: "validation-agent", owns: ["c4", "c5"], rounds: [["missing-user-ok"], []] },
  ],
  "experiment-assignment": [
    { name: "assignment-agent", owns: ["a1", "a2", "a4"], rounds: [["random-variant", "unknown-as-200"], ["unknown-as-200"]] },
    { name: "validation-agent", owns: ["a3"], rounds: [[]] },
  ],
};

const MAX_ROUNDS = 2;

export type RoundReport = {
  round: number;
  claimed: string[];
  verified: string[];
  falseClaims: string[];
  feedback: string[];
  criteria: CriterionResult[];
};
export type WorkerReport = { name: string; owns: string[]; rounds: RoundReport[]; outcome: "merged" | "escalated" };
export type PipelineReport =
  | { ticket: string; stage: "lint"; refused: true; findings: Finding[] }
  | { ticket: string; stage: "done"; refused: false; findings: Finding[]; workers: WorkerReport[]; merged: boolean; summary: string };

export function runPipeline(ticketId: string): PipelineReport | undefined {
  const ticket: Ticket | undefined = TICKETS.find((t) => t.id === ticketId);
  if (!ticket) return undefined;
  const l = lint(ticket);
  if (!l.executable) return { ticket: ticket.id, stage: "lint", refused: true, findings: l.findings };
  const factory = HANDLERS[ticket.id];
  const workers: WorkerReport[] = PLANS[ticket.id].map((w) => {
    const rounds: RoundReport[] = [];
    let outcome: WorkerReport["outcome"] = "escalated";
    for (let r = 0; r < MAX_ROUNDS; r++) {
      const defects = new Set(w.rounds[Math.min(r, w.rounds.length - 1)]);
      const criteria = verifyAll(ticket, w.owns, factory(defects));
      const claimed = [...w.owns];
      const verified = criteria.filter((c) => c.pass).map((c) => c.id);
      const falseClaims = claimed.filter((id) => !verified.includes(id));
      const feedback = criteria.filter((c) => !c.pass).map((c) => `${c.id}: ` + c.results.filter((x) => !x.ok).map((x) => `${x.check} failed (${x.detail})`).join("; "));
      rounds.push({ round: r + 1, claimed, verified, falseClaims, feedback, criteria });
      if (!falseClaims.length) {
        outcome = "merged";
        break;
      }
    }
    return { name: w.name, owns: w.owns, rounds, outcome };
  });
  const merged = workers.every((w) => w.outcome === "merged");
  const escalated = workers.filter((w) => w.outcome === "escalated").map((w) => w.name);
  const summary = merged
    ? `All ${workers.length} agents verified and merged.`
    : `Held back: ${escalated.join(", ")} still fail after ${MAX_ROUNDS} rounds. A human reviews before anything merges.`;
  return { ticket: ticket.id, stage: "done", refused: false, findings: l.findings, workers, merged, summary };
}
