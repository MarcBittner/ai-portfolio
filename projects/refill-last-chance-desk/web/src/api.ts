import type { Answer, MeasureId, Question, Rule, TimelineData } from "./types";

export class Refused extends Error {}

async function call<T>(url: string, body?: unknown): Promise<T> {
  let r: Response;
  const signal = AbortSignal.timeout(60_000);
  try {
    r = await fetch(url, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal } : { signal });
  } catch {
    throw new Error("The server cannot be reached. Your files and settings are still here.");
  }
  const j = await r.json().catch(() => null);
  if (r.ok && j) return j as T;
  const d = j?.detail;
  if (typeof d === "string") throw new Refused(d);
  if (Array.isArray(d)) throw new Refused(d.map((x) => `${x.loc.slice(1).join(" ")}: ${x.msg}`).join(". "));
  throw new Error("The server did not answer. Your files and settings are still here.");
}

export const getSample = () => call<Question>("/api/sample");
export const getAnswer = (q: Question) => call<Answer>("/api/outreach", q);
export const getTimeline = (q: Question, member: string, measure: MeasureId, off: Rule[], skip: string) =>
  call<TimelineData>("/api/timeline", { claims: q.claims, members: q.members, stays: q.stays, today: q.today, member, measure, off, skip });
