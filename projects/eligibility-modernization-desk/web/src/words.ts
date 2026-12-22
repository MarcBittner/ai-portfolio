import type { State } from "./api";

export function cutoverStatus(s: Pick<State, "open" | "routedToNew">): string {
  if (s.routedToNew) return "Live decisions come from the new Spring Boot service.";
  if (s.open === 0) return "Every difference is resolved. The new service can take live decisions.";
  return `Cutover blocked: ${s.open} ${s.open === 1 ? "difference" : "differences"} still open.`;
}

export const eventWord = { PENDING: "Retrying", DELIVERED: "Delivered", PARKED: "Parked for replay" } as const;
