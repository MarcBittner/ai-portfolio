import type { Conversation, Decisions, Desk } from "./types";

export const EMPTY: Decisions = {
  handed_over: [], corrected: [], answer_set_aside: {}, safety_set_aside: {}, fix: {}, tried: {}, looked: [], closed: {},
};
const KEY = "answer-lookback-v1";

/** Anything unreadable in the browser's storage counts as a fresh start. */
export function restore(text: string | null): Decisions {
  try {
    const saved = JSON.parse(text ?? "null");
    if (!saved || typeof saved !== "object") return EMPTY;
    const out = { ...EMPTY } as Record<string, unknown>;
    for (const [k, empty] of Object.entries(EMPTY)) {
      const v = saved[k];
      if (v && typeof v === "object" && Array.isArray(v) === Array.isArray(empty)) out[k] = v;
    }
    return out as Decisions;
  } catch {
    return EMPTY;
  }
}
export const load = () => { try { return restore(localStorage.getItem(KEY)); } catch { return EMPTY; } };
export const save = (d: Decisions) => { try { localStorage.setItem(KEY, JSON.stringify(d)); } catch { /* private mode */ } };

export function span(minutes: number): string {
  const d = Math.floor(minutes / 1440), h = Math.floor((minutes % 1440) / 60), m = minutes % 60;
  if (d) return `${d} d ${h} h`;
  return h ? `${h} h ${m} min` : `${m} min`;
}

const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export function day(iso: string): string {
  const d = new Date(iso.slice(0, 10) + "T00:00:00Z");
  return `${DAYS[d.getUTCDay()]} ${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`;
}
export const moment = (iso: string) => `${day(iso)}, ${iso.slice(11, 16)}`;

/** Splits a text around the quotes found in it, so that they can be marked. */
export function marked(text: string, quotes: string[]): { text: string; hit: boolean }[] {
  const on = new Array<boolean>(text.length).fill(false);
  for (const q of quotes) {
    const at = q ? text.indexOf(q) : -1;
    if (at >= 0) on.fill(true, at, at + q.length);
  }
  const out: { text: string; hit: boolean }[] = [];
  for (let i = 0; i < text.length; i++) {
    const last = out[out.length - 1];
    if (last && last.hit === on[i]) last.text += text[i];
    else out.push({ text: text[i], hit: on[i] });
  }
  return out;
}

export const reportOpen = (c: Conversation, d: Decisions) =>
  !!c.clock && !d.handed_over.includes(c.id) && !(c.id in d.safety_set_aside);
export const answerOpen = (c: Conversation, d: Decisions) =>
  !!c.cause && !d.corrected.includes(c.id) && !(c.id in d.answer_set_aside);

/** "Needs action" counts that follow the visitor's own decisions. */
export function counts(desk: Desk, d: Decisions) {
  return {
    reports: desk.conversations.filter((c) => reportOpen(c, d)).length,
    answers: desk.conversations.filter((c) => answerOpen(c, d)).length,
  };
}

export type Step = { n: number; text: string; button: string; go: string; focus: string };

/** The guided path: one next step, worked out from what was already decided. */
export function nextStep(desk: Desk, d: Decisions): Step | null {
  const dev = desk.deviations[0];
  const first = desk.conversations.find((c) => c.id === desk.queue[0])!;
  const look = `#lookback/${encodeURIComponent(dev.key)}`;
  if (d.closed[dev.key]) return null;
  if (reportOpen(first, d)) {
    return { n: 1, text: `A doctor reported a hospital stay in ${first.id}. Nobody told drug safety.`, button: "Show me", go: `#queue/${first.id}`, focus: "hand-over" };
  }
  if (!d.looked.includes(dev.key)) {
    return { n: 2, text: "The dose in that answer was wrong too. Find out who else got it.", button: "Show me", go: `#queue/${first.id}`, focus: "find-all" };
  }
  const waiting = dev.affected.filter((id) => !d.corrected.includes(id) && !(id in d.answer_set_aside));
  if (waiting.length) {
    return { n: 3, text: "Read the corrections and approve them.", button: "Show me", go: look, focus: "approve" };
  }
  const tried = d.tried[dev.key] ?? [];
  if (!tried.length) {
    return { n: 4, text: "Test the obvious fix: delete the old version.", button: "Show me", go: look, focus: "fix-delete_old" };
  }
  if (d.fix[dev.key] !== "in_force") {
    return { n: 4, text: "Now test the version in force for each country.", button: "Show me", go: look, focus: "fix-in_force" };
  }
  return { n: 5, text: "The fix passes. Close the deviation and read the record.", button: "Show me", go: look, focus: "close" };
}

/** Where a day falls between the first and the last day shown, in percent. */
export function place(iso: string, from: string, to: string): number {
  const t = (s: string) => Date.parse(s.length > 10 ? `${s}:00Z` : `${s}T00:00:00Z`);
  return Math.min(100, Math.max(0, ((t(iso) - t(from)) / (t(to) - t(from))) * 100));
}
