export type FollowUp = "none" | "working" | "rebill_requested" | "writeoff_pending" | "written_off";
export type Position = "paid" | "denied" | "underpaid" | "no_response" | "awaiting" | "written_off";

export const REASONS: Record<string, string> = {
  "CO-16": "Claim is missing information",
  "CO-18": "Payer says it is a duplicate",
  "CO-29": "Filed after the time limit",
  "CO-45": "Paid below the agreed rate",
  "CO-197": "No prior authorization",
};

export const NO_RESPONSE_DAYS = 30;

export interface ClaimFacts {
  expectedCents: number;
  serviceDate: Date;
  followUp: string;
  remits: { paidCents: number; reasonCode: string | null }[];
}

export function position(claim: ClaimFacts, now: Date): { position: Position; paidCents: number; openCents: number; reasonCode: string | null } {
  const paidCents = claim.remits.reduce((sum, r) => sum + r.paidCents, 0);
  const reasonCode = [...claim.remits].reverse().find((r) => r.reasonCode)?.reasonCode ?? null;
  const short = Math.max(0, claim.expectedCents - paidCents);
  const result = (p: Position, openCents = short) => ({ position: p, paidCents, openCents, reasonCode });

  if (claim.followUp === "written_off") return result("written_off", 0);
  if (short === 0) return result("paid", 0);
  if (claim.remits.length === 0) {
    const days = (now.getTime() - claim.serviceDate.getTime()) / 86_400_000;
    return result(days > NO_RESPONSE_DAYS ? "no_response" : "awaiting");
  }
  return result(paidCents === 0 ? "denied" : "underpaid");
}
