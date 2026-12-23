import type { Person, SecurityRequest } from "./types.js";

export const PEOPLE: Person[] = [
  { id: "maya", name: "Maya (engineer)", group: "Requesters", department: "Engineering" },
  { id: "omar", name: "Omar (finance)", group: "Requesters", department: "Finance" },
  { id: "priya", name: "Priya (security analyst)", group: "Cyber Analysts", department: "Security" },
  { id: "lena", name: "Lena (CISO)", group: "CISO", department: "Security" },
  { id: "sam", name: "Sam (finance lead)", group: "Department Leads", department: "Finance" },
];

export const personById = (id: string): Person | undefined => PEOPLE.find((p) => p.id === id);

export function canSee(p: Person, r: SecurityRequest): boolean {
  if (p.group === "Cyber Analysts" || p.group === "CISO") return true;
  if (p.group === "Department Leads") return r.department === p.department;
  return r.requester === p.id;
}

export function canReadJustification(p: Person, r: SecurityRequest): boolean {
  return p.group === "Cyber Analysts" || p.group === "CISO" || r.requester === p.id;
}

export function decisionBlocker(p: Person, r: SecurityRequest): string | null {
  if (r.status !== "Waiting for analyst" && r.status !== "Waiting for CISO") return "This request is not waiting for a decision.";
  if (r.requester === p.id) return "Nobody can approve their own request.";
  if (r.status === "Waiting for CISO") return p.group === "CISO" ? null : "Only the CISO group can decide this step.";
  if (p.group === "Cyber Analysts") return null;
  if (p.group === "CISO" && r.escalated) return null;
  return "Only the Cyber Analysts group can decide this step.";
}
