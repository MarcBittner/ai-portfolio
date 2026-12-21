import type { Claims, Role } from "./auth";

export type Status = "submitted" | "in_review" | "needs_security" | "approved" | "rejected";
export type Kind = "housing_allowance" | "pay_correction" | "direct_deposit_change" | "retro_pay";

export interface Case {
  id: string; kind: Kind; employee: string; amount: number; note: string;
  status: Status; createdBy: string; history: { at: number; by: string; to: Status; why: string }[];
}

export const KINDS: Record<Kind, string> = {
  housing_allowance: "Housing allowance change",
  pay_correction: "Pay correction",
  direct_deposit_change: "Direct deposit change",
  retro_pay: "Retroactive pay",
};
export const SECURITY_LIMIT = 5000;

const NEXT: Record<Status, Status[]> = {
  submitted: ["in_review", "rejected"],
  in_review: ["approved", "needs_security", "rejected"],
  needs_security: ["approved", "rejected"],
  approved: [],
  rejected: [],
};

export interface Decision { ok: boolean; status?: number; error?: string }

export function mayTransition(c: Case, to: Status, who: Claims): Decision {
  if (!NEXT[c.status].includes(to)) return { ok: false, status: 409, error: `cannot go from ${c.status} to ${to}` };
  const has = (r: Role) => who.groups.includes(r);
  if (c.status === "needs_security") return has("security_officer") ? { ok: true } : { ok: false, status: 403, error: "needs a security officer" };
  if (!has("supervisor")) return { ok: false, status: 403, error: "needs a supervisor" };
  if (to === "approved" && (c.amount > SECURITY_LIMIT || c.kind === "direct_deposit_change"))
    return { ok: false, status: 422, error: c.kind === "direct_deposit_change" ? "direct deposit changes always need security review" : `amounts over ${SECURITY_LIMIT} need security review` };
  if (c.createdBy === who.sub) return { ok: false, status: 403, error: "you cannot decide your own case" };
  return { ok: true };
}

export function validateNew(b: Record<string, unknown>): { ok: true; value: Pick<Case, "kind" | "employee" | "amount" | "note"> } | { ok: false; error: string } {
  if (typeof b.kind !== "string" || !Object.hasOwn(KINDS, b.kind)) return { ok: false, error: `kind must be one of ${Object.keys(KINDS).join(", ")}` };
  const employee = typeof b.employee === "string" ? b.employee.trim() : "";
  if (!/^E\d{4}$/.test(employee)) return { ok: false, error: "employee must look like E1042" };
  const amount = Number(b.amount);
  if (!Number.isFinite(amount) || amount < 0 || amount > 1_000_000) return { ok: false, error: "amount must be between 0 and 1,000,000" };
  const note = typeof b.note === "string" ? b.note.trim().slice(0, 300) : "";
  return { ok: true, value: { kind: b.kind as Kind, employee, amount, note } };
}
