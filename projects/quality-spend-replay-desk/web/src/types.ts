export type Outcome = { changes: number; hours: number; major: number; minor: number; review: number; pipeline: number; manual: number; wait: number; review_longer: number; lost: number };
export type Area = { area: string; bought: string[]; weeks: number; limit: number; now: Outcome; then: Outcome; over: number };
export type Result = { areas: Area[]; weeks: number; excess: number; hours: number; hours_now: number; major: number; major_now: number };
export type Advised = Result & { plan: Record<string, string[]>; limits_met: boolean; weeks_needed: number | null };
export type Defect = { id: string; area: string; defect: string; found_by: string; author: string; risk: string; repair: number; note: string; cause: string; source: string; why: string; testable: boolean; line: number };
export type AiReview = { area: string; low_risk: number; changes: number; found_major: number; found_minor: number; slip_major: number; slip_minor: number; hours: number; answer: "yes" | "no" };
export type Who = { changes: number; escaped: number; major: number };
export type Effect = { hours: number; major: number; minor: number };
export type Report = {
  advised: Advised; mine: Result | null; defects: Defect[]; ai_review: AiReview[]; effects: Record<string, Record<string, Effect>>;
  authors: { area: string; ai: Who; person: Who }[]; changes: number; budget: number; catch: number; costs: Record<string, number>; limits: Record<string, number>;
};
export type Settings = { csv: string | null; causes: Record<string, string>; budget: number; catch: number; costs: Record<string, number>; limits: Record<string, number>; mine: Record<string, string[]> | null;
  /** The quote behind each cause that the model suggested and the reader kept. */
  quotes: Record<string, string> };
export type Sample = { csv: string; options: Record<string, { name: string; weeks: number; does: string }>; causes: Record<string, string>; budget: number; catch: number; limits: Record<string, number>; model: boolean };
export type Reading = { id: string; cause: string; words: string; source: "model" | "rules"; why: string };
export type Readings = { source: "model" | "rules"; label: string; why: string; readings: Reading[] };
