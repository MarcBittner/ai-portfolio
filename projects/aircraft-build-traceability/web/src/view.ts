import type { Event, Status, Step, Unit } from "./types";

export const STATUS_LABEL: Record<Status, string> = {
  ready: "Ready to release",
  blocked: "Cannot release",
  released: "Released",
  recall: "Released, needs action",
};

export const words = (s: string) => s.replace(/_/g, " ");

export const nextStep = (u: Unit): Step | undefined =>
  u.released_by ? undefined : u.steps.find((s) => !s.signed_by);

export const openNcr = (u: Unit, seq: number) => u.ncrs.find((n) => n.seq === seq && !n.disposition);

export const describe = (e: Event) =>
  Object.entries(e.detail)
    .filter(([, v]) => v !== null && !(Array.isArray(v) && v.length === 0))
    .map(([k, v]) => `${words(k)}: ${Array.isArray(v) ? v.join(", ") : String(v)}`)
    .join("; ");
