import type { Allowed } from "./advise";
import { isDate } from "./calendar";
import { readPlan, type Texts } from "./intake";
import type { Change } from "./types";

export interface Saved { texts: Texts; changes: Change[]; allowed: Allowed; floor: number }

const text = (x: unknown): x is string => typeof x === "string";

function isChange(c: Record<string, unknown>): boolean {
  switch (c?.type) {
    case "first": case "stop": return text(c.id);
    case "owner": return text(c.id) && text(c.to);
    case "swap": return [c.a, c.b, c.weekA, c.weekB].every(text);
    case "coach": return [c.person, c.mentor, c.area].every(text);
    case "redate": return text(c.id) && text(c.due) && isDate(c.due);
    case "outage": return text(c.service) && text(c.date) && isDate(c.date) && typeof c.minutes === "number" && c.minutes > 0;
    case "out": return text(c.person) && text(c.from) && isDate(c.from) && text(c.to) && isDate(c.to);
    default: return false;
  }
}

/** Reads what this browser kept. Anything that no longer fits gives null, and the sample is shown. */
export function restore(json: string | null): Saved | null {
  try {
    const s = JSON.parse(json ?? "null");
    if (!s || ![s.texts?.people, s.texts?.work, s.texts?.rules].every(text) || !Array.isArray(s.changes)) return null;
    if (!["lend", "swap", "stop", "coach"].every((k) => typeof s.allowed?.[k] === "boolean")) return null;
    if (!Number.isInteger(s.floor) || s.floor < 0 || s.floor > 100) return null;
    if ("errors" in readPlan(s.texts) || !s.changes.every(isChange)) return null;
    return s;
  } catch {
    return null;
  }
}
