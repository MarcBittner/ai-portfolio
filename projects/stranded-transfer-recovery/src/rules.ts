import type { Action, Partner, Status } from "./types.js";

/** Why an operator action is not allowed right now, or null when it is safe. */
export function refusal(status: Status, partner: Partner, action: Action): string | null {
  if (status === "completed") return "The bank has been paid. There is nothing left to do.";
  if (status === "refunded") return "The customer has been refunded. There is nothing left to do.";

  if (status === "stopped") {
    return action === "restart"
      ? null
      : `The worker stopped before it recorded partner ${partner}'s answer. The bank may already be paid. Restart the worker first.`;
  }
  if (action === "restart") return "The worker is running. There is nothing to restart.";

  if (status === "unknown") {
    if (action === "check" || action === "resend") return null;
    const risk = action === "reroute"
      ? "Paying through partner B now could pay the bank twice."
      : "Refunding now could give the money back and still pay the bank.";
    return `Partner ${partner} has not said what happened. ${risk} First ask partner ${partner}, or resend with the same key.`;
  }

  if (action === "refund") return null;
  if (action === "reroute") {
    return partner === "A" ? null : "There is no other payout partner left. Refund the customer.";
  }
  return `Partner ${partner} gave a final answer: rejected. Asking or resending will not change it.`;
}
