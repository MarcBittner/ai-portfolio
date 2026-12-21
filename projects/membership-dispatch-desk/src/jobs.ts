import type { Claims } from "./auth";

export type Status = "needs_scoping" | "ready" | "assigned" | "in_progress" | "done" | "cancelled";
export type Category = "plumbing" | "electrical" | "carpentry" | "painting" | "other";

export interface Job {
  id: string; category: Category; member: string; address: string; note: string;
  estimateHours?: number; owner?: string; status: Status; createdBy: string;
  history: { at: number; by: string; to: Status; why: string }[];
}

export const CATEGORIES: Record<Category, string> = {
  plumbing: "Plumbing", electrical: "Electrical", carpentry: "Carpentry", painting: "Painting", other: "Not sure / other",
};
export const VISIT_LIMIT_HOURS = 4;
export const MAX_ACTIVE = 3;
export const ACTIVE: Status[] = ["assigned", "in_progress"];

const NEXT: Record<Status, Status[]> = {
  needs_scoping: ["ready", "cancelled"],
  ready: ["assigned", "cancelled"],
  assigned: ["assigned", "in_progress", "cancelled"],
  in_progress: ["done"],
  done: [],
  cancelled: [],
};

export interface Move { to: Status; why?: string; handyman?: string; estimateHours?: number }
export interface Decision { ok: boolean; status?: number; error?: string }

const no = (status: number, error: string): Decision => ({ ok: false, status, error });

export function mayMove(j: Job, m: Move, who: Claims, activeFor: (handyman: string) => number, isHandyman: (id: string) => boolean): Decision {
  if (!NEXT[j.status].includes(m.to)) return no(409, `cannot go from ${j.status.replace("_", " ")} to ${m.to.replace("_", " ")}`);
  const has = (r: string) => (who.groups as string[]).includes(r);
  const why = (m.why ?? "").trim();

  if (m.to === "cancelled") {
    return has("dispatcher") || j.createdBy === who.sub ? { ok: true } : no(403, "only the member who asked, or a dispatcher, can cancel");
  }
  if (m.to === "in_progress" || m.to === "done") {
    if (j.owner !== who.sub) return no(403, `only the owner (${j.owner}) can ${m.to === "done" ? "close" : "start"} this job`);
    if (m.to === "done" && why.length < 5) return no(422, "closing a job needs a completion note");
    return { ok: true };
  }
  if (!has("dispatcher")) return no(403, "needs a dispatcher");
  if (m.to === "ready") {
    const h = Number(m.estimateHours);
    return Number.isFinite(h) && h >= 0.5 && h <= 16 ? { ok: true } : no(422, "scoping needs an estimate between 0.5 and 16 hours");
  }
  const h = m.handyman ?? "";
  if (!isHandyman(h)) return no(422, "pick a handyman");
  if (j.status === "assigned" && why.length < 5) return no(422, "reassigning needs a reason, so the old owner and the member are told why");
  if ((j.estimateHours ?? 0) > VISIT_LIMIT_HOURS && !has("ops_lead"))
    return no(422, `jobs over ${VISIT_LIMIT_HOURS} hours go beyond a standard visit and need an ops lead`);
  if (h !== j.owner && activeFor(h) >= MAX_ACTIVE) return no(409, `${h} already has ${MAX_ACTIVE} active jobs`);
  return { ok: true };
}

export function validateNew(b: Record<string, unknown>): { ok: true; value: Pick<Job, "category" | "member" | "address" | "note"> } | { ok: false; error: string } {
  if (typeof b.category !== "string" || !Object.hasOwn(CATEGORIES, b.category)) return { ok: false, error: `category must be one of ${Object.keys(CATEGORIES).join(", ")}` };
  const member = typeof b.member === "string" ? b.member.trim() : "";
  if (!/^M\d{4}$/.test(member)) return { ok: false, error: "member must look like M2041" };
  const address = typeof b.address === "string" ? b.address.trim().slice(0, 120) : "";
  if (address.length < 5) return { ok: false, error: "address is required" };
  const note = typeof b.note === "string" ? b.note.trim().slice(0, 300) : "";
  return { ok: true, value: { category: b.category as Category, member, address, note } };
}
