import { addBusinessDays, localDate, localToUtc, nextDate, openIntervals, openMinutes } from "./calendar";
import { CLOCK_RULES, type Contract, type HistoryEvent, type Level, type ProviderTerms, type RuleId, type Ticket } from "./types";

const MINUTE = 60_000;
/** A question put to the caller this shortly before the hold still belongs to the hold. */
const ASK_GRACE = 15 * MINUTE;

export interface Segment {
  from: number;
  to: number;
  kind: "running" | "paused" | "elsewhere" | "resolved" | "earlier";
  group: string;
  hold: string | null;
  /** Set when the ticket was on hold but the contract keeps the clock running. */
  rule: RuleId | null;
}

export interface ClockResult {
  counted: boolean;
  reason: "ok" | "not-resolved" | "resolved-by-other" | "reopened-after-month" | "no-terms";
  level: Level;
  minutes: number;
  target: number;
  met: boolean;
  openedAt: number;
  resolvedAt: number | null;
  breachedAt: number | null;
  segments: Segment[];
}

const DONE = ["Resolved", "Closed", "Canceled"];
const rank = (l: string) => Number(l.slice(1));

interface Moment {
  from: number;
  to: number;
  state: string;
  hold: string;
  group: string;
  holdStart: number;
}

function moments(t: Ticket, until: number): Moment[] {
  const out: Moment[] = [];
  let cur = { state: "New", hold: "", group: "Unassigned", holdStart: 0 };
  let at = t.events[0].at;
  for (const e of [...t.events.filter((x) => x.at < until), null]) {
    const to = e?.at ?? until;
    if (to > at) out.push({ from: at, to, ...cur });
    at = to;
    if (!e) break;
    if (e.field === "state") cur = { ...cur, state: e.value, holdStart: e.value === "On Hold" && cur.state !== "On Hold" ? e.at : cur.holdStart };
    if (e.field === "hold_reason") cur = { ...cur, hold: e.value };
    if (e.field === "assignment_group") cur = { ...cur, group: e.value || "Unassigned" };
  }
  return out;
}

/** Splits one stretch of hold into the parts that pause the clock and the parts that do not. */
function holdPieces(m: Moment, comments: HistoryEvent[], terms: ProviderTerms, rules: Set<RuleId>) {
  const permitted = terms.pauseReasons.some((r) => r.toLowerCase() === m.hold.toLowerCase());
  if (!permitted) return [{ from: m.from, to: m.to, rule: rules.has("hold-reason") ? ("hold-reason" as const) : null }];
  if (m.hold.toLowerCase() !== "awaiting caller") return [{ from: m.from, to: m.to, rule: null }];

  const pieces: { from: number; to: number; rule: RuleId | null }[] = [];
  // With that point given up we grant a question by phone when the hold began, so only later remarks answer it.
  let asked = !rules.has("hold-not-asked");
  let onRecord = false;
  let answered = false;
  let at = m.from;
  for (const c of comments) {
    if (c.at < m.holdStart - ASK_GRACE || c.at >= m.to) continue;
    const before: { asked: boolean; answered: boolean } = { asked, answered };
    if (c.side !== "caller") {
      asked = true;
      onRecord = true;
      answered = false;
    } else if (asked && (onRecord || c.at >= m.holdStart) && rules.has("hold-after-reply")) answered = true;
    if ((before.asked !== asked || before.answered !== answered) && c.at > at) {
      pieces.push({ from: at, to: c.at, rule: voidedBy(before.asked, before.answered) });
      at = c.at;
    }
  }
  pieces.push({ from: at, to: m.to, rule: voidedBy(asked, answered) });
  return pieces;
}
const voidedBy = (asked: boolean, answered: boolean): RuleId | null =>
  !asked ? "hold-not-asked" : answered ? "hold-after-reply" : null;

const cache = new WeakMap<Ticket, WeakMap<ProviderTerms, Map<string, ClockResult>>>();

/**
 * The resolution clock of one ticket for one provider in the contract's month.
 * With no rules it reads as the provider's own tool does: every hold pauses, a reopened or returned
 * ticket starts at zero, and the last priority is the one that counts.
 */
export function runClock(t: Ticket, terms: ProviderTerms, contract: Contract, rules: Set<RuleId>): ClockResult {
  let byTerms = cache.get(t);
  if (!byTerms) cache.set(t, (byTerms = new WeakMap()));
  let byRules = byTerms.get(terms);
  if (!byRules) byTerms.set(terms, (byRules = new Map()));
  const key = CLOCK_RULES.filter((r) => rules.has(r)).join();
  let result = byRules.get(key);
  if (!result) byRules.set(key, (result = compute(t, terms, contract, rules)));
  return result;
}

function compute(t: Ticket, terms: ProviderTerms, contract: Contract, rules: Set<RuleId>): ClockResult {
  const tz = contract.timezone;
  const monthStart = localToUtc(tz, contract.month + "-01", 0);
  const monthEnd = localToUtc(tz, nextDate(contract.month + "-01", 31).slice(0, 7) + "-01", 0);
  const openedAt = t.events[0].at;
  const result: ClockResult = {
    counted: false,
    reason: "not-resolved",
    level: "P5",
    minutes: 0,
    target: 0,
    met: false,
    openedAt,
    resolvedAt: null,
    breachedAt: null,
    segments: [],
  };

  const resolves: { at: number; cancelled: boolean }[] = [];
  const reopens: { at: number; resolved: number }[] = [];
  let state = "New";
  for (const e of t.events) {
    if (e.field !== "state") continue;
    if (DONE.includes(e.value) && !DONE.includes(state)) resolves.push({ at: e.at, cancelled: e.value === "Canceled" });
    if (!DONE.includes(e.value) && DONE.includes(state)) reopens.push({ at: e.at, resolved: resolves[resolves.length - 1].at });
    state = e.value;
  }
  const last = resolves.filter((r) => r.at < monthEnd).pop();
  // A ticket reopened before the month ended was not resolved in it.
  if (!last || last.at < monthStart || last.cancelled || reopens.some((r) => r.at > last.at && r.at < monthEnd)) return result;
  const end = last.at;
  result.resolvedAt = end;

  let group = "Unassigned";
  let cameIn = openedAt;
  for (const e of t.events) {
    if (e.field !== "assignment_group" || e.at > end) continue;
    if (terms.groups.includes(e.value) && !terms.groups.includes(group)) cameIn = e.at;
    group = e.value;
  }
  if (!terms.groups.includes(group)) return { ...result, reason: "resolved-by-other" };

  const inWindow = (r: { at: number; resolved: number }) =>
    localDate(tz, r.at) <= addBusinessDays(terms.calendar, localDate(tz, r.resolved), terms.reopenDays);

  let level = "" as Level;
  let start = openedAt;
  for (const e of t.events) {
    if (e.field !== "priority" || e.at >= monthEnd) continue;
    if (!level) level = e.value as Level;
    else if (rank(e.value) < rank(level)) {
      level = e.value as Level;
      if (e.at < end) start = Math.max(start, e.at);
    } else if (rank(e.value) > rank(level) && !(e.side === "provider" && rules.has("downgrade"))) level = e.value as Level;
  }
  for (const r of reopens) if (r.at < end && !(rules.has("reopen") && inWindow(r))) start = Math.max(start, r.at);
  if (!rules.has("handoff")) start = Math.max(start, cameIn);

  const levelTerms = terms.levels[level];
  if (!levelTerms) return { ...result, level, reason: "no-terms" };
  const calendar = levelTerms.allDay ? null : terms.calendar;
  const comments = t.events.filter((e) => e.field === "comments");
  const segments: Segment[] = [];
  const add = (from: number, to: number, kind: Segment["kind"], m: Moment, rule: RuleId | null = null) => {
    if (to <= from) return;
    const hold = m.state === "On Hold" ? m.hold || "No reason given" : null;
    if (from < start && to > start) {
      segments.push({ from, to: start, kind: "earlier", group: m.group, hold, rule: null });
      from = start;
    }
    segments.push({ from, to, kind: to <= start ? "earlier" : kind, group: m.group, hold, rule });
  };
  for (const m of moments(t, end)) {
    if (DONE.includes(m.state)) add(m.from, m.to, "resolved", m);
    else if (!terms.groups.includes(m.group)) add(m.from, m.to, "elsewhere", m);
    else if (m.state === "On Hold") {
      for (const p of holdPieces(m, comments, terms, rules)) {
        const pauses = p.rule === null;
        add(p.from, p.to, pauses ? "paused" : "running", m, p.rule);
      }
    } else add(m.from, m.to, "running", m);
  }

  const target = levelTerms.hours * 60;
  let ran = 0;
  let breachedAt: number | null = null;
  for (const s of segments) {
    if (s.kind !== "running") continue;
    for (const [a, b] of openIntervals(calendar, s.from, s.to)) {
      const added = (b - a) / MINUTE;
      if (breachedAt === null && ran + added > target) breachedAt = a + (target - ran) * MINUTE;
      ran += added;
    }
  }
  const base = { ...result, level, target, minutes: Math.round(ran), met: ran <= target, breachedAt, segments };
  if (rules.has("reopen") && reopens.some((r) => r.at >= monthEnd && r.resolved === end && inWindow(r))) {
    return { ...base, reason: "reopened-after-month" };
  }
  return { ...base, counted: true, reason: "ok" };
}

export interface ClockStep {
  rule: RuleId;
  added: number;
  levelFrom: Level;
  levelTo: Level;
}

/** Walks from the provider's clock to the contract's, one rule at a time, so the minutes add up. */
export function explainClock(t: Ticket, terms: ProviderTerms, contract: Contract, dropped: Set<RuleId> = new Set()) {
  const on = new Set<RuleId>();
  const lenient = runClock(t, terms, contract, on);
  let previous = lenient;
  const steps: ClockStep[] = [];
  for (const rule of CLOCK_RULES) {
    if (dropped.has(rule)) continue;
    on.add(rule);
    const next = runClock(t, terms, contract, on);
    if (next.minutes !== previous.minutes || next.level !== previous.level || next.counted !== previous.counted) {
      steps.push({ rule, added: next.minutes - previous.minutes, levelFrom: previous.level, levelTo: next.level });
    }
    previous = next;
  }
  return { lenient, steps, contract: previous };
}

/** Service minutes each group held the ticket while the user was waiting, valid pauses left out. */
export function waitByHolder(t: Ticket, clock: ClockResult, terms: ProviderTerms): Record<string, number> {
  const calendar = terms.levels[clock.level]?.allDay ? null : terms.calendar;
  const out: Record<string, number> = {};
  for (const s of clock.segments) {
    if (s.kind === "paused" || s.kind === "resolved" || s.kind === "earlier") continue;
    const minutes = openMinutes(calendar, s.from, s.to);
    if (minutes > 0) out[s.group] = (out[s.group] ?? 0) + minutes;
  }
  for (const k of Object.keys(out)) out[k] = Math.round(out[k]);
  return out;
}
