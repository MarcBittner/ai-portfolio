import { answerCells } from "./model";
import { calibrate, judge, trend } from "./results";
import type { Judgement, Trend, Verdict } from "./results";
import { answerOwner } from "./work";
import type { Data, Diagnosis, ExportRow, Line, Plan, Settings, TrackerRow, WorkItem } from "./types";
import { TYPES } from "./types";

export interface Dates { launch: string; from: string; to: string }
export interface Commitment { items: Line[]; dates: Dates; before: Diagnosis }
export interface Result {
  item: Line; measure: "clicks" | "answers"; before: number; after: number; raw: number; effect: number; noise: number;
  verdict: Verdict; positionBefore: number | null; positionAfter: number | null; section: string;
}
export interface Review { label: string; results: Result[]; trends: Record<string, Trend>; rates: Settings["rates"] }

export const VERDICT_NAME: Record<Verdict, string> = {
  met: "Met", short: "Fell short", none: "No effect", worse: "Got worse", unreadable: "Cannot tell",
};

const DAY = 86_400_000;
const iso = (t: number) => new Date(t).toISOString().slice(0, 10);
export const showDate = (d: string, year = false) =>
  new Date(d + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", ...(year ? { year: "numeric" } : {}), timeZone: "UTC" });

/** Measuring starts on the first Monday after launch and takes 28 whole days, so every weekday counts four times. */
export function datesFor(launchBy: string): Dates {
  const parsed = Date.parse(launchBy + "T00:00:00Z");
  const launch = Number.isFinite(parsed) ? parsed : Math.floor(Date.now() / DAY) * DAY;
  let from = launch + DAY;
  while (new Date(from).getUTCDay() !== 1) from += DAY;
  return { launch: iso(launch), from: iso(from), to: iso(from + 27 * DAY) };
}

export const commit = (plan: Plan, before: Diagnosis, launchBy: string): Commitment =>
  ({ items: plan.lines.filter((l) => l.status === "go"), dates: datesFor(launchBy), before });

/** Single pieces of work, with a batch opened up. */
export const shippedWork = (c: Commitment): WorkItem[] => c.items.flatMap((l) => l.members ?? [l]).map((w) => ({
  id: w.id, type: w.type, pages: w.pages, title: w.title, wording: w.wording, requester: w.requester, source: w.source, searches: w.searches,
}));

export function review(c: Commitment, after: Diagnosis, tracker: TrackerRow[], rates: Settings["rates"]): Review {
  const touched = new Set(c.items.flatMap((l) => l.pages));
  const old = new Map(c.before.pages.map((p) => [p.page, p]));
  const now = new Map(after.pages.map((p) => [p.page, p]));
  const pairs = (section?: string) => c.before.pages
    .filter((p) => !touched.has(p.page) && now.has(p.page) && (!section || p.section === section))
    .map((p): [number, number] => [p.now, now.get(p.page)!.now]);
  const all = trend(pairs());
  const trends: Record<string, Trend> = {};
  for (const section of ["learn", "shop"]) {
    const own = trend(pairs(section));
    trends[section] = own.pages >= 3 ? own : all;
  }
  const marks = new Map(tracker.map((t) => [t.query, t]));
  const owner = answerOwner(c.before);

  const results = c.items.map((item): Result => {
    const sum = (m: typeof old) => item.pages.reduce((t, p) => t + (m.get(p)?.now ?? 0), 0);
    const section = old.get(item.pages[0])?.section ?? "learn";
    const before = sum(old);
    const raw = sum(now);
    const j: Judgement = judge(before, raw, item.clicks, trends[section]);
    const base = {
      item, before, raw, section, positionBefore: old.get(item.pages[0])?.positionNow ?? null, positionAfter: now.get(item.pages[0])?.positionNow ?? null,
    };
    if (item.type !== "cite") return { ...base, measure: "clicks", after: j.adjusted, effect: j.effect, noise: j.noise, verdict: j.verdict };

    let had = 0;
    let has = 0;
    let known = false;
    for (const page of item.pages) for (const q of old.get(page)?.queries ?? []) {
      const next = marks.get(q.query);
      const a = answerCells(q.tracker);
      const b = answerCells(next ?? null);
      if (!q.cur || !a.tracked || !b.tracked || owner.get(q.query) !== page) continue;
      known = true;
      // The same number of searches on both sides, so growth in demand cannot pass for a citation.
      had += (q.cur.impressions * a.cited) / a.tracked;
      has += (q.cur.impressions * b.cited) / b.tracked;
    }
    const effect = has - had;
    const verdict: Verdict = !known ? "unreadable" : effect >= item.answers.low ? "met" : effect > 0 ? "short" : effect < 0 ? "worse" : "none";
    return { ...base, measure: "answers", before: had, after: has, raw: has, effect, noise: 0, verdict };
  });

  const next = { ...rates };
  for (const type of TYPES) {
    const achieved = results.filter((r) => r.item.type === type && r.verdict !== "unreadable")
      .map((r) => r.effect / Math.max(1, r.measure === "answers" ? r.item.answers.base : r.item.clicks.base));
    next[type] = calibrate(rates[type], achieved);
  }
  return { label: `${showDate(c.dates.from)} to ${showDate(c.dates.to, true)}`, results, trends, rates: next };
}

/** Work that failed is not offered again for the same page. */
export function triedNotes(r: Review, launch: string): Record<string, string> {
  const notes: Record<string, string> = {};
  for (const x of r.results) {
    if (x.verdict !== "none" && x.verdict !== "worse") continue;
    for (const w of x.item.members ?? [x.item]) {
      notes[w.id] = `Tried with the ${showDate(launch)} launch and it ${x.verdict === "none" ? "had no effect we could prove" : "made things worse"}. Find another cause before anyone does it again.`;
    }
  }
  return notes;
}

export function nextLaunch(launch: string): string {
  return iso(Date.parse(launch + "T00:00:00Z") + 35 * DAY);
}

/** The old baseline stays, so a loss from before the first launch is still seen as a loss. */
export function nextData(d: Data, cur: ExportRow[], tracker: TrackerRow[]): Data {
  const first = new Map(d.tracker.map((t) => [t.query, t.before]));
  return { ...d, cur, tracker: tracker.map((t) => ({ ...t, before: first.get(t.query) ?? t.before })) };
}
