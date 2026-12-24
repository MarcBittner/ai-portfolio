import { isDate } from "./dates";
import { parsePlan, parseRequests, planTable, requestTable } from "./parse";
import { sample } from "./sample";
import { MAX_OPEN, type Pins } from "./search";
import { RATE_KEYS, type Brief, type Project } from "./types";

export interface Decision { revision: number; text: string; before: { project: Project; pins: Pins; selection: string[] } }
export interface Desk { project: Project; pins: Pins; selection: string[]; issued: Decision[] }

type Limits = { [K in keyof Brief as Brief[K] extends number ? K : never]: [min: number, max: number] };
export const LIMITS: Limits = {
  siteW: [50, 5000], siteD: [50, 5000], drawingDays: [0, 60], contingency: [0, 1e9], seatsOnSale: [0, 100_000], paraSeatsOnSale: [0, 100_000],
  paraWheelchairPct: [0, 10], laneClear: [1, 100], tentGap: [0, 200], tentGroupMax: [0, 1e6], gateInchPerPerson: [0.05, 2], approachDepth: [0, 200],
  moveFee: [0, 1e6], creditPct: [0, 100],
};

export const freshDesk = (project = sample()): Desk => ({ project, pins: {}, selection: project.requests.map((r) => r.id), issued: [] });

const between = (v: unknown, [lo, hi]: [number, number]) => typeof v === "number" && Number.isFinite(v) && v >= lo && v <= hi;

/** A saved desk is input like any other: it goes through the same table checks as a pasted one. */
export function readDesk(raw: string | null): Desk | null {
  if (!raw) return null;
  try {
    const d = JSON.parse(raw) as Desk;
    const { project: p } = d, b = p.brief;
    const numbers = (Object.keys(LIMITS) as (keyof Limits)[]).every((k) => between(b[k], LIMITS[k]));
    const rates = RATE_KEYS.every((k) => between(b.rates[k], [0, 1e7]));
    if (!numbers || !rates || !isDate(b.statusDate) || !isDate(b.freezeDate) || p.requests.length > MAX_OPEN || !Number.isInteger(p.revision)) return null;
    if (parsePlan(planTable(p.plan)).errors.length) return null;
    if (p.requests.length && parseRequests(requestTable(p.requests), p.plan).errors.length) return null;
    const known = sample().reviewers;
    const reviewers = known.map((r) => ({ ...r, days: p.reviewers.find((x) => x.id === r.id)?.days ?? NaN }));
    if (reviewers.some((r) => !between(r.days, [0, 90]))) return null;
    if (!Array.isArray(d.issued) || d.issued.some((i) => typeof i.text !== "string" || !i.before?.project)) return null;
    return { ...d, project: { ...p, venue: String(p.venue), reviewers }, selection: p.requests.map((r) => r.id).filter((id) => d.selection.includes(id)), pins: d.pins ?? {} };
  } catch {
    return null;
  }
}
