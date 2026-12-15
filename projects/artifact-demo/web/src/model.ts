import type { Ghost, Proposal, RuleInfo } from "./types";

export function proposalFor(proposals: Proposal[], findingId: string | null): Proposal | null {
  if (!findingId) return null;
  const mine = proposals.filter((p) => p.finding_id === findingId);
  return mine.length ? mine[mine.length - 1] : null;
}

export function selectGhost(proposal: Proposal | null): Ghost | null {
  return proposal && proposal.status === "pending" ? proposal.ghost : null;
}

export function describeChange(change: Record<string, string> | null): string {
  if (!change) return "No single part change clears this safely; it needs an engineer.";
  switch (change.action) {
    case "add_decoupling":
      return `Add a ${change.value} capacitor from ${change.net} to GND beside ${change.ref}.`;
    case "set_value":
      return `Change ${change.ref} to ${change.value}.`;
    case "set_field":
      return `Set ${change.ref} ${change.field} to ${change.value}.`;
    default:
      return "Unknown change.";
  }
}

export function requiredReviewer(rules: RuleInfo[], rule: string) {
  return rules.find((r) => r.rule === rule)?.reviewer ?? null;
}
