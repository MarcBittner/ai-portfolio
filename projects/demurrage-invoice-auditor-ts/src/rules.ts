import { HOLIDAYS, INVOICE, INVOICE_WINDOW_DAYS, LINES, TARIFF } from "./data.ts";
import type { InvoiceLine, Tariff } from "./data.ts";
import { addDays, days, diffDays, isWeekday } from "./dates.ts";
import type { Ev } from "./feeds.ts";

export const RULES: Record<string, string> = {
  FREE_TIME: "billed during free time",
  HOLD: "billed while the container was on a customs hold",
  CLOSED: "billed on a day the terminal was closed",
  NO_APPOINTMENT: "billed when no empty return appointment was available",
  AFTER_END: "billed after the container had already left or been returned",
  RATE: "daily rate above the tariff",
  DUPLICATE: "same container, charge and days already billed on an earlier line",
  LATE_INVOICE: `invoice issued more than ${INVOICE_WINDOW_DAYS} days after the last charge`,
  FEED_CONFLICT: "the two feeds disagree and the difference changes the amount",
  MISSING_EVENT: "no event shows when the clock started or stopped",
};

export type Range = [from: string, to: string];
export type Verdict = "ok" | "dispute" | "review";

export interface CalendarDay {
  date: string;
  status: string;
  billed: number;
  allowed: number;
}

export interface Finding {
  rule: string;
  text: string;
  amount: number;
}

export interface LineResult {
  line: string;
  container: string;
  charge: string;
  from: string;
  to: string;
  rate: number;
  billed: number;
  allowed: number;
  overcharge: number;
  atStake: number;
  verdict: Verdict;
  range: number[] | null;
  calendar: CalendarDay[];
  findings: Finding[];
}

export interface Totals {
  billed: number;
  dispute: number;
  review: number;
  linesOk: number;
  linesDispute: number;
  linesReview: number;
}

const sortedDays = (events: Ev[], c: string, k: string): string[] =>
  events.filter((e) => e.c === c && e.k === k).map((e) => e.d).sort();

export function excludedDays(events: Ev[], cntr: string, charge: string, extra: Range[] = []): Map<string, string> {
  const out = new Map<string, string>();
  const releases = sortedDays(events, cntr, "hold_off");
  for (const start of sortedDays(events, cntr, "hold_on")) {
    const end = releases.find((r) => r >= start) ?? start;
    for (const d of days(start, end)) out.set(d, "HOLD");
  }
  for (const e of events) {
    if (e.k === "closed" && (e.c === "*" || e.c === cntr)) out.set(e.d, "CLOSED");
    if (e.k === "no_appointment" && (e.c === "*" || e.c === cntr) && charge === "detention") out.set(e.d, "NO_APPOINTMENT");
  }
  if (charge === "detention") {
    for (const [a, b] of extra) for (const d of days(a, b)) out.set(d, "NO_APPOINTMENT");
  }
  return out;
}

function price(line: InvoiceLine, start: string, end: string, excluded: Map<string, string>, tariff: Tariff): [number, CalendarDay[]] {
  const countsAll = tariff.freeCounts === "calendar days";
  let freeLeft = tariff.freeDays;
  const status = new Map<string, string>();
  for (const d of days(addDays(start, 1), end)) {
    const ex = excluded.get(d);
    if (ex) status.set(d, ex);
    else if (freeLeft) {
      status.set(d, "FREE_TIME");
      if (countsAll || (isWeekday(d) && !HOLIDAYS.has(d))) freeLeft -= 1;
    } else status.set(d, "CHARGEABLE");
  }
  const rate = Math.min(line.rate, tariff.rate);
  const calendar = days(line.from, line.to).map((d) => {
    const s = d > end ? "AFTER_END" : (status.get(d) ?? "FREE_TIME");
    return { date: d, status: s, billed: line.rate, allowed: s === "CHARGEABLE" ? rate : 0 };
  });
  return [calendar.reduce((n, c) => n + c.allowed, 0), calendar];
}

export function auditLine(
  line: InvoiceLine, events: Ev[], earlier: InvoiceLine[] = [], extra: Range[] = [], issued: string = INVOICE.issued,
): LineResult {
  const tariff = TARIFF[line.charge];
  const billed = line.rate * (diffDays(line.to, line.from) + 1);
  const out: LineResult = {
    line: line.line, container: line.container, charge: line.charge, from: line.from, to: line.to,
    rate: line.rate, billed, allowed: billed, overcharge: 0, atStake: 0, verdict: "ok", range: null,
    calendar: [], findings: [],
  };
  const finish = (verdict: Verdict, allowed: number, findings: [string, number][]): LineResult => {
    out.verdict = verdict;
    out.allowed = allowed;
    out.overcharge = verdict === "dispute" ? billed - allowed : 0;
    out.findings = findings.map(([rule, amount]) => ({ rule, text: RULES[rule], amount }));
    return out;
  };

  for (const prev of earlier) {
    if (prev.container === line.container && prev.charge === line.charge && prev.from <= line.to && line.from <= prev.to) {
      return finish("dispute", 0, [["DUPLICATE", billed]]);
    }
  }
  if (diffDays(issued, line.to) > INVOICE_WINDOW_DAYS) return finish("dispute", 0, [["LATE_INVOICE", billed]]);
  const starts = sortedDays(events, line.container, tariff.start);
  const ends = sortedDays(events, line.container, tariff.end);
  if (!starts.length || !ends.length) {
    out.atStake = billed;
    return finish("review", billed, [["MISSING_EVENT", billed]]);
  }
  const excluded = excludedDays(events, line.container, line.charge, extra);
  const options = starts.flatMap((s) => ends.map((e) => price(line, s, e, excluded, tariff)));
  const amounts = [...new Set(options.map((o) => o[0]))].sort((a, b) => a - b);
  const [allowed, calendar] = options[options.length - 1];
  out.calendar = calendar;
  if (amounts.length > 1) {
    out.atStake = amounts[amounts.length - 1] - amounts[0];
    out.range = [amounts[0], amounts[amounts.length - 1]];
    return finish("review", billed, [["FEED_CONFLICT", out.atStake]]);
  }
  const byRule = new Map<string, number>();
  for (const c of calendar) {
    if (c.status !== "CHARGEABLE") byRule.set(c.status, (byRule.get(c.status) ?? 0) + c.billed);
    else if (c.billed > c.allowed) byRule.set("RATE", (byRule.get("RATE") ?? 0) + c.billed - c.allowed);
  }
  return finish(byRule.size ? "dispute" : "ok", allowed, [...byRule.entries()]);
}

export function audit(events: Ev[], lines: InvoiceLine[] = LINES, extra: Range[] = [], issued?: string) {
  const results = lines.map((ln, i) => auditLine(ln, events, lines.slice(0, i), extra, issued));
  const sum = (f: (r: LineResult) => number) => results.reduce((n, r) => n + f(r), 0);
  const totals: Totals = {
    billed: sum((r) => r.billed),
    dispute: sum((r) => r.overcharge),
    review: sum((r) => r.atStake),
    linesOk: results.filter((r) => r.verdict === "ok").length,
    linesDispute: results.filter((r) => r.verdict === "dispute").length,
    linesReview: results.filter((r) => r.verdict === "review").length,
  };
  return { lines: results, totals };
}

export type AuditResult = ReturnType<typeof audit>;
