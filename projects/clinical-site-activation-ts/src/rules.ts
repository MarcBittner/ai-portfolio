import type { Item, Status } from "./db.ts";

export const NEXT: Record<Status, Status[]> = {
  planned: ["contracting"],
  contracting: ["irb_review"],
  irb_review: ["training"],
  training: ["active"],
  active: ["paused"],
  paused: ["active"],
};

export const REQUIRES: Partial<Record<Status, Item[]>> = {
  irb_review: ["contract_signed"],
  training: ["contract_signed", "irb_approved"],
  active: ["contract_signed", "irb_approved", "staff_trained", "equipment_ready"],
};

export function missingFor(target: Status, done: Set<string>): Item[] {
  return (REQUIRES[target] ?? []).filter((i) => !done.has(i));
}

export function canMove(from: Status, to: Status): boolean {
  return NEXT[from].includes(to);
}
