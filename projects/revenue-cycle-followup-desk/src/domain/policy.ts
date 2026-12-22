export type Role = "analyst" | "lead" | "auditor";
export type Action = "take" | "note" | "rebill" | "request_writeoff" | "approve_writeoff" | "reject_writeoff" | "certify";

export interface User {
  id: string;
  name: string;
  role: Role;
}

export const USERS: User[] = [
  { id: "analyst", name: "A. Rivera", role: "analyst" },
  { id: "lead", name: "J. Chen", role: "lead" },
  { id: "auditor", name: "M. Okafor", role: "auditor" },
];

const ALLOWED: Record<Role, Action[]> = {
  analyst: ["take", "note", "rebill", "request_writeoff"],
  lead: ["take", "note", "rebill", "request_writeoff", "approve_writeoff", "reject_writeoff", "certify"],
  auditor: [],
};

export interface ClaimState {
  followUp: string;
  openCents: number;
  writeoffRequester: string | null;
}

/** Returns why the action is refused, or null when it is allowed. */
export function refusal(user: User, action: Action, claim?: ClaimState): string | null {
  if (!ALLOWED[user.role].includes(action)) return `The ${user.role} role cannot do this.`;
  if (!claim || action === "note") return null;
  const deciding = action === "approve_writeoff" || action === "reject_writeoff";
  if (deciding) {
    if (claim.followUp !== "writeoff_pending") return "No write-off is waiting on this claim.";
    if (claim.writeoffRequester === user.name) return "A write-off must be approved by someone other than the person who asked for it.";
    return null;
  }
  if (claim.openCents === 0) return "This claim has no open balance.";
  if (claim.followUp === "writeoff_pending") return "A write-off is waiting for a decision on this claim.";
  return null;
}
