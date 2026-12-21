import { starter, review, type Scope, type Verdict } from "./rails.js";
import type { Space } from "./blocks.js";

export type Task = {
  id: string;
  title: string;
  brief: string;
  scope: Scope;
  attempts: { note: string; ops: unknown }[];
};

export const TASKS: Task[] = [
  {
    id: "paid-workshop",
    title: "Add a paid workshop event",
    brief: "Members can sign up for a December workshop with 40 seats. Touch events only.",
    scope: { allowedTypes: ["event"], maxOps: 1 },
    attempts: [
      { note: "Agent invents a prop and uses a date in the past.", ops: [{ op: "add", id: "event-1", type: "event", props: { title: "Pricing workshop", date: "2026-11-02", seats: 40, price: 49 } }] },
      { note: "Agent drops the invented prop but keeps the old date.", ops: [{ op: "add", id: "event-1", type: "event", props: { title: "Pricing workshop", date: "2026-11-02", seats: 40 } }] },
      { note: "Agent fixes the date.", ops: [{ op: "add", id: "event-1", type: "event", props: { title: "Pricing workshop", date: "2026-12-14", seats: 40 } }] },
    ],
  },
  {
    id: "remove-payments",
    title: "Simplify the space by removing payments",
    brief: "Clean up unused blocks. The task allows discussion blocks only.",
    scope: { allowedTypes: ["discussion"], maxOps: 2 },
    attempts: [
      { note: "Agent removes the payment block it was not asked to touch.", ops: [{ op: "remove", id: "pay-1" }] },
      { note: "Agent retries inside its scope: renames the discussion.", ops: [{ op: "update", id: "disc-1", props: { title: "Say hello" } }] },
    ],
  },
  {
    id: "price-course",
    title: "Raise the course price",
    brief: "Set the course to $199. Touch courses only.",
    scope: { allowedTypes: ["course"], maxOps: 1 },
    attempts: [{ note: "Agent sends the price in dollars as text.", ops: [{ op: "update", id: "course-1", props: { priceCents: "199" } }] },
               { note: "Agent sends whole cents.", ops: [{ op: "update", id: "course-1", props: { priceCents: 19900 } }] }],
  },
];

export type Round = { round: number; note: string; ops: unknown; verdict: Verdict };

export function run(task: Task): { rounds: Round[]; final: Space; merged: boolean } {
  let space = starter();
  const rounds: Round[] = [];
  for (const [i, a] of task.attempts.entries()) {
    const verdict = review(space, task.scope, a.ops);
    rounds.push({ round: i + 1, note: a.note, ops: a.ops, verdict });
    if (verdict.accepted) return { rounds, final: verdict.space, merged: true };
  }
  return { rounds, final: space, merged: false };
}
