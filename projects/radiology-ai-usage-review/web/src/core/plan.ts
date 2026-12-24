import { type Analysis, analyse, ENOUGH, FEW, findCauses, inSegment, outcome, savedByPromise } from "./analyse";
import { dayOf } from "./dates";
import type { Cause, Fix, Segment, Settings, Study } from "./types";

export interface Edit {
  leadDays?: number;
  yourDays?: number;
  ruledOut?: boolean;
}
export interface Option {
  fix: Fix;
  lands: number;
  held: boolean;
  ruledOut: boolean;
  chosen: boolean;
  /** Share used if this were the only fix, once it is live. */
  alone: number;
}
export interface Plan {
  eligible: number;
  today: number;
  base: number;
  options: Option[];
  chosen: Fix[];
  daysSpent: number;
  verdict: "already" | "reaches" | "short" | "past" | "no_data";
  projected: number;
  /** Share used with every fix you allow, and with every fix there is, once all are live. */
  full: number;
  fullAll: number;
  firstPass: number | null;
}
export interface Agreed {
  fix: Fix;
  lands: number;
}
export interface FixCheck extends Agreed {
  verdict: "worked" | "part" | "not_working" | "too_early";
  studies: number;
  lossAfterFix: number;
  missed: Segment | null;
}

const MAX_FIXES = 10;
const round = (share: number) => Math.round(share * 1000) / 1000;
const median = (v: number[]) => {
  const s = [...v].sort((a, b) => a - b), m = s.length >> 1;
  return s.length ? (s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2) : 0;
};
const quoted = (s: Segment) => (s.dimension === "description" ? `"${s.value}"` : s.value);

function openers(a: Analysis) {
  const judged = a.readers.filter((r) => r.total >= ENOUGH);
  const active = judged.filter((r) => r.opened > 0);
  const middle = median(active.map((r) => r.opened / r.total));
  return { blocked: judged.filter((r) => r.opened === 0), below: active.filter((r) => r.opened / r.total <= middle - 0.05), middle };
}

function causeFix(c: Cause): Fix {
  const seg = c.segment, rest = c.restTotal ? c.restLost / c.restTotal : 0;
  const common = { id: `${c.step}:${seg.dimension}:${seg.value}`, step: c.step, segment: seg, readers: [], trustChange: true,
    lossNow: c.lost / c.total, lossAfter: rest };
  if (c.step === "not_sent") {
    const ask = seg.dimension === "description" ? `Add "${seg.value}" to the AI routing rule`
      : seg.dimension === "device" ? `Forward ${seg.value} to the AI` : `Find out why "${seg.value}" studies are not forwarded to the AI`;
    return { ...common, kind: "route", title: ask, ask, owner: "Trust PACS team", leadDays: 14, yourDays: 0.5,
      why: `${c.lost} of ${c.total} never left the trust` };
  }
  const ask = `Stop the AI rejecting studies from ${quoted(seg)} (${c.reason})`;
  return { ...common, kind: "reject", title: ask, ask, owner: "Our engineering", leadDays: 21, yourDays: 1,
    why: `${c.lost} of ${c.total} came back without a result` };
}

export function findFixes(a: Analysis, settings: Settings): Fix[] {
  const fixes = a.causes.map(causeFix);
  if (a.late.slowAi >= 10)
    fixes.push({ id: "late:speed", kind: "speed", step: "late", segment: null, readers: [], owner: "Our engineering", leadDays: 10,
      yourDays: 0.5, trustChange: false, title: `Bring results back within ${settings.promisedMinutes} minutes`,
      ask: `Bring results back within ${settings.promisedMinutes} minutes`,
      why: `${a.late.slowAi} results came after the report, and would not have at the promised speed`,
      lossNow: a.late.slowAi / a.eligible, lossAfter: 0 });
  const { blocked, below, middle } = openers(a);
  const names = (list: { reader: string }[]) => list.map((r) => r.reader).join(", ");
  const people = (list: unknown[]) => (list.length === 1 ? "reader" : "readers");
  if (blocked.length && middle > 0)
    fixes.push({ id: "not_opened:access", kind: "access", step: "not_opened", segment: null, readers: blocked.map((r) => r.reader),
      owner: "Trust PACS team", leadDays: 7, yourDays: 0.5, trustChange: false,
      title: `Give ${people(blocked)} ${names(blocked)} access to AI results`,
      ask: `Give ${people(blocked)} ${names(blocked)} access to AI results`,
      why: `0 of ${blocked.reduce((n, r) => n + r.total, 0)} opened. That points to a missing permission or screen, not a habit`,
      lossNow: 1, lossAfter: 1 - middle });
  const openedAll = a.readers.reduce((n, r) => n + r.opened, 0), seen = a.readers.reduce((n, r) => n + r.total, 0);
  if (seen >= ENOUGH && (middle || openedAll / seen) < 0.5 && settings.displayOpenRate > middle)
    fixes.push({ id: "not_opened:display", kind: "display", step: "not_opened", segment: null, readers: [], owner: "Trust PACS team",
      leadDays: 21, yourDays: 1, trustChange: true, title: "Show the AI result in the reading layout",
      ask: "Show the AI result in the default reading layout, without an extra click",
      why: `Even the middle reader opens ${Math.round(middle * 100)}%. When nobody opens results, the screen is the problem`,
      lossNow: 1 - openedAll / seen, lossAfter: 1 - settings.displayOpenRate });
  if (below.length) {
    const total = below.reduce((n, r) => n + r.total, 0);
    fixes.push({ id: "not_opened:training", kind: "training", step: "not_opened", segment: null, readers: below.map((r) => r.reader),
      owner: "You", leadDays: 7, yourDays: 2, trustChange: false, title: `Training day for ${people(below)} ${names(below)}`,
      ask: `Release ${people(below)} ${names(below)} for a short training session`,
      why: `They open results less than the site's middle reader (${Math.round(middle * 100)}%)`,
      lossNow: 1 - below.reduce((n, r) => n + r.opened, 0) / total, lossAfter: 1 - middle });
  }
  return fixes.slice(0, MAX_FIXES);
}

/** Expected share used with a set of fixes live. A study saved at one step still has to survive the later ones. */
export function shareModel(a: Analysis, settings: Settings, fixes: Fix[]): (live: number) => number {
  const { middle } = openers(a);
  const rates = new Map(a.readers.map((r) => [r.reader, r]));
  const seen = a.readers.reduce((n, r) => n + r.total, 0);
  const overall = seen ? a.used / seen : 0;
  const bit = (kind: Fix["kind"]) => fixes.reduce((m, f, i) => (f.kind === kind ? m | (1 << i) : m), 0);
  const speed = bit("speed"), access = bit("access"), display = bit("display"), training = bit("training");
  const group = (kind: Fix["kind"]) => new Set(fixes.find((f) => f.kind === kind)?.readers);
  const blocked = group("access"), trained = group("training");

  const openRate = (reader: string, live: number, own: boolean) => {
    const r = rates.get(reader);
    const judged = !!r && r.total >= ENOUGH;
    // Readers with too few studies keep their own count, but recovered studies sent to them use the site's rate.
    let rate = r && (own || judged) ? r.opened / r.total : overall;
    const lift = live & display ? settings.displayOpenRate : 0;
    if (blocked.has(reader)) return live & access ? Math.max(middle, lift) : rate;
    rate = Math.max(rate, lift);
    return live & training && trained.has(reader) ? Math.max(rate, middle) : rate;
  };

  // Lost studies grouped by the fix that would save them, with the chance that it does.
  interface Lost { fix: number; saves: number; source: string; reader: string; n: number }
  const groups = { not_sent: new Map<string, Lost>(), no_result: new Map<string, Lost>(), late: new Map<string, Lost>() };
  const sources = new Map<string, { results: number; inTime: number; slow: number }>();
  let sent = 0, results = 0, inTime = 0, slow = 0;
  for (const s of a.studies) {
    const o = outcome(s);
    if (o !== "not_sent") sent++;
    if (s.sent !== null && s.result !== null) {
      const t = sources.get(s.source) ?? { results: 0, inTime: 0, slow: 0 };
      const saved = o === "late" && savedByPromise(s, settings.promisedMinutes);
      results++; t.results++;
      if (o !== "late") { inTime++; t.inTime++; }
      if (saved) { slow++; t.slow++; }
      sources.set(s.source, t);
    }
    if (o === "used" || o === "not_opened") continue;
    const i = fixes.findIndex((f) => f.step === o && (f.segment ? inSegment(s, f.segment) : f.kind === "speed" && savedByPromise(s, settings.promisedMinutes)));
    if (i < 0) continue;
    const key = `${i}|${s.source}|${s.reader}`;
    const g = groups[o].get(key) ?? { fix: i, saves: 1 - fixes[i].lossAfter / fixes[i].lossNow, source: s.source, reader: s.reader, n: 0 };
    g.n++;
    groups[o].set(key, g);
  }
  const sum = (m: Map<string, Lost>, live: number, worth: (g: Lost) => number) =>
    [...m.values()].reduce((t, g) => t + (live & (1 << g.fix) ? g.n * g.saves * worth(g) : 0), 0);

  return (live) => {
    if (!a.eligible) return 0;
    const inTimeRate = (source: string) => {
      const t = sources.get(source);
      const [r, ok, sl] = t && t.results >= ENOUGH ? [t.results, t.inTime, t.slow] : [results, inTime, slow];
      return r ? (ok + (live & speed ? sl : 0)) / r : 0;
    };
    const resultRate = sent ? (results + sum(groups.no_result, live, () => 1)) / sent : 0;
    const opened = a.readers.reduce((t, r) => t + r.total * openRate(r.reader, live, true), 0);
    const later = (g: Lost) => inTimeRate(g.source) * openRate(g.reader, live, false);
    return (opened + sum(groups.not_sent, live, (g) => resultRate * later(g)) + sum(groups.no_result, live, later)
      + sum(groups.late, live, (g) => openRate(g.reader, live, false))) / a.eligible;
  };
}

export function makePlan(a: Analysis, settings: Settings, edits: Record<string, Edit>): Plan {
  const today = a.to + 1;
  const fixes = findFixes(a, settings).map((f) => ({ ...f, leadDays: edits[f.id]?.leadDays ?? f.leadDays, yourDays: edits[f.id]?.yourDays ?? f.yourDays }));
  const share = shareModel(a, settings, fixes);
  const cache = new Map<number, number>();
  const at = (live: number) => cache.get(live) ?? (cache.set(live, share(live)), cache.get(live)!);
  const landing = fixes.map((f) => {
    const day = today + f.leadDays, { freezeFrom, freezeTo } = settings;
    const held = f.trustChange && freezeFrom !== null && freezeTo !== null && day >= freezeFrom && day <= freezeTo;
    return { day: held ? freezeTo! + 1 : day, held };
  });
  const order = fixes.map((_, i) => i).sort((x, y) => landing[x].day - landing[y].day);

  /** Average over the measured window: each stretch of days counts with the fixes live on it. */
  const measured = (set: number, review: number) => {
    const from = review - settings.windowDays;
    let live = 0, day = from, total = 0;
    for (const i of order) {
      if (!(set & (1 << i))) continue;
      const until = Math.min(Math.max(landing[i].day, from), review);
      total += (until - day) * at(live);
      day = until;
      live |= 1 << i;
    }
    return (total + (review - day) * at(live)) / settings.windowDays;
  };

  const ruledOut = fixes.map((f) => !!edits[f.id]?.ruledOut);
  const allowed = fixes.reduce((m, _, i) => (ruledOut[i] ? m : m | (1 << i)), 0);
  const cost = (set: number) => fixes.reduce((t, f, i) => (set & (1 << i) ? t + f.yourDays : t), 0);
  const sets: number[] = [];
  for (let s = 0; s < 1 << fixes.length; s++) if ((s & ~allowed) === 0 && cost(s) <= settings.daysAvailable + 1e-9) sets.push(s);
  const target = round(settings.target);
  const passes = (s: number, review: number) => round(measured(s, review)) >= target;
  const pick = (from: number[], better: (x: number, y: number) => number) => from.reduce((b, s) => (better(s, b) < 0 ? s : b));
  const review = settings.reviewDay;

  let verdict: Plan["verdict"], best = 0, firstPass: number | null = null;
  if (a.eligible < FEW) verdict = "no_data";
  else if (review <= today) verdict = "past";
  else if (passes(0, review)) verdict = "already";
  else {
    const cheapest = (date: number) => {
      const ok = sets.filter((s) => passes(s, date));
      return ok.length ? pick(ok, (x, y) => cost(x) - cost(y) || measured(y, date) - measured(x, date)) : null;
    };
    const now = cheapest(review);
    verdict = now === null ? "short" : "reaches";
    best = now ?? pick(sets, (x, y) => round(measured(y, review)) - round(measured(x, review)) || cost(x) - cost(y));
    // Every fix has landed a year on; if that is not enough, no later date helps.
    if (now === null) for (let d = review + 1; d <= review + 365; d++) {
      const s = cheapest(d);
      if (s !== null) { firstPass = d; best = s; break; }
    }
  }
  return {
    eligible: a.eligible, today, base: at(0), chosen: fixes.filter((_, i) => best & (1 << i)), daysSpent: cost(best), verdict,
    projected: measured(best, review), full: at(allowed), fullAll: at((1 << fixes.length) - 1), firstPass,
    options: fixes.map((fix, i) => ({ fix, lands: landing[i].day, held: landing[i].held, ruledOut: ruledOut[i],
      chosen: !!(best & (1 << i)), alone: at(1 << i) })),
  };
}

/** The agreement after "Agree this plan": the new plan, and older fixes only if they are already live. */
export function agree(agreed: Agreed[], plan: Plan, lastDay: number): Agreed[] {
  const now = plan.options.filter((o) => o.chosen).map(({ fix, lands }) => ({ fix, lands })), ids = new Set(now.map((n) => n.fix.id));
  return [...agreed.filter((g) => g.lands <= lastDay && !ids.has(g.fix.id)), ...now];
}

/** Fixes still on their way keep the date that was agreed, instead of starting their lead time again. */
export function carry(agreed: Agreed[], lastDay: number): Record<string, Edit> {
  return Object.fromEntries(agreed.filter((g) => g.lands > lastDay).map((g) => [g.fix.id, { leadDays: g.lands - lastDay - 1 }]));
}

/** Compares what each agreed fix was meant to do with what a later log shows since the day it landed. */
export function evaluate(agreed: Agreed[], later: Study[], settings: Settings): FixCheck[] {
  const last = later.reduce((m, s) => Math.max(m, dayOf(s.acquired)), 0);
  return agreed.map(({ fix, lands }) => {
    // A second fix at the same step finishes the job of the first, so both are judged from the day the later one landed.
    const from = Math.max(lands, ...agreed.filter((a) => a.fix.step === fix.step && a.lands <= last).map((a) => a.lands));
    const since = analyse(later.filter((s) => dayOf(s.acquired) >= from), { ...settings, windowDays: 100000 });
    let pop: Study[];
    if (fix.segment) pop = since.studies.filter((s) => inSegment(s, fix.segment!) && (fix.step === "not_sent" || s.sent !== null));
    else if (fix.kind === "speed") pop = since.studies;
    else pop = since.studies.filter((s) => ["used", "not_opened"].includes(outcome(s)) && (!fix.readers.length || fix.readers.includes(s.reader)));
    const lost = pop.filter((s) => outcome(s) === fix.step && (fix.kind !== "speed" || savedByPromise(s, settings.promisedMinutes))).length;
    const after = pop.length ? lost / pop.length : 0;
    const done = fix.lossNow > fix.lossAfter ? (fix.lossNow - after) / (fix.lossNow - fix.lossAfter) : 1;
    const verdict = pop.length < ENOUGH ? "too_early" : done >= 0.75 ? "worked" : done >= 0.25 ? "part" : "not_working";
    const missed = verdict === "part" && fix.segment ? findCauses(pop, fix.step).causes[0]?.segment ?? null : null;
    return { fix, lands, verdict, studies: pop.length, lossAfterFix: after, missed };
  });
}

/** Studies from before the last landed fix describe a site that no longer exists; a week after it is enough to go on. */
export function countFrom(agreed: Agreed[], lastDay: number): number {
  return Math.max(-Infinity, ...agreed.map((a) => a.lands).filter((d) => d <= lastDay - 6));
}

/** The share actually used in the window that a review date closes, for a review that is already past. */
export function measuredAt(all: Study[], settings: Settings): Analysis {
  return analyse(all.filter((s) => dayOf(s.acquired) < settings.reviewDay), settings, settings.reviewDay - settings.windowDays);
}
