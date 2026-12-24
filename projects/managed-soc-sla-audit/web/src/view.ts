import type { Case, LogEvent, Reply } from "./types";

const at = (iso: string) => Date.parse(iso);

export function duration(minutes: number): string {
  if (minutes < 60) return `${minutes} min`;
  const rest = minutes % 60;
  return `${Math.floor(minutes / 60)} h${rest ? ` ${rest} min` : ""}`;
}

export function money(amount: number, currency: string): string {
  return `${amount.toLocaleString("en-US", { maximumFractionDigits: 0 })} ${currency}`;
}

export function when(iso: string, zone: string): string {
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: zone, weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hour12: false,
  }).format(new Date(iso));
}

export const place = (zone: string) => zone.split("/").at(-1)!.replaceAll("_", " ");

/** 2026-11 as November 2026; anything else as it was typed. */
export function monthName(month: string): string {
  return /^\d{4}-(0[1-9]|1[0-2])$/.test(month)
    ? new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", month: "long", year: "numeric" }).format(new Date(`${month}-01T00:00:00Z`))
    : month;
}

/** Reading the same reply again must not undo what a person has already settled. */
export const keepSettled = (found: Reply, before: Reply | null): Reply => ({
  ...found,
  rows: found.rows.map((r) => ({
    ...r, proof: before?.rows.find((b) => b.case === r.case && b.time === r.time && b.event === r.event && b.detail === r.detail)?.proof ?? r.proof,
  })),
});

export function day(iso: string): string {
  return new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", day: "numeric", month: "long", year: "numeric" })
    .format(new Date(`${iso}T00:00:00Z`));
}

const NAMES: Record<string, string> = {
  alert_fired: "Alert raised", case_opened: "Case opened", automatic_ack: "Automatic acknowledgement",
  analyst_started: "Analyst started", clock_paused: "Clock stopped", clock_resumed: "Clock started again",
  finding: "Finding written", severity_changed: "Severity set to", escalated: "Escalated by", closed: "Closed as",
  question_received: "Question received", answered: "Answered", acknowledged: "Acknowledged", contained: "Contained",
  reopened: "Reopened",
};
export const eventName = (e: { event: string; detail: string }) =>
  `${NAMES[e.event] ?? e.event}${["severity_changed", "escalated", "closed"].includes(e.event) ? ` ${e.detail}` : ""}`;

export type Bar = { kind: "in" | "over" | "pause" | "us" | "handoff"; left: number; width: number; label: string };
export type Lane = { name: string; bars: Bar[]; end: string };

type Piece = { kind: Bar["kind"]; from: number; to: number };

/** Splits a run into work and pauses, and marks the work done after the limit has been used up. */
export function pieces(start: number, stop: number, pauses: [number, number][], limit: number): Piece[] {
  const out: Piece[] = [];
  let now = start, left = limit;
  const work = (to: number) => {
    const edge = Math.min(to, now + left);
    if (edge > now) out.push({ kind: "in", from: now, to: edge });
    if (to > edge) out.push({ kind: "over", from: edge, to });
    left -= edge - now;
    now = to;
  };
  for (const [a, b] of pauses) {
    const from = Math.max(a, now), to = Math.min(b, stop);
    if (to <= from) continue;
    work(from);
    out.push({ kind: "pause", from, to });
    now = to;
  }
  if (stop > now) work(stop);
  return out;
}

const LABEL = {
  in: "Clock running, inside the limit", over: "Clock running, past the limit", pause: "Clock stopped",
  us: "With us", handoff: "Sent, but not seen",
};

export function lanes(c: Case): { lanes: Lane[]; marks: { n: number; left: number; e: LogEvent }[]; span: number } | null {
  if (!c.events.length) return null;
  const counted = c.events.filter((e) => e.proof !== "claimed");
  const zero = at(counted[0]?.time ?? c.events[0].time);
  const last = Math.max(...counted.map((e) => at(e.time)), zero + 60_000);
  const x = (t: number) => (100 * (t - zero)) / (last - zero);
  const bar = (p: Piece): Bar => ({
    kind: p.kind, left: x(p.from), width: x(p.to) - x(p.from),
    label: `${LABEL[p.kind]}: ${duration(Math.ceil((p.to - p.from) / 60_000))}`,
  });
  const out: Lane[] = [];
  const clock = c.escalate ?? c.triage;
  const spans = (s: Case["pauses"]) => s.map((p) => [at(p.from), at(p.to)] as [number, number]);
  if (c.started_at && clock) {
    const start = at(c.started_at), limit = clock.limit * 60_000;
    const stop = clock.stopped_at ? at(clock.stopped_at) : last;
    const told = c.reported.escalate ?? c.reported.triage;
    if (told !== null) {
      const opened = counted.find((e) => e.event === "case_opened");
      const from = opened ? at(opened.time) : start;
      let to = from + told * 60_000;
      for (const [a, b] of spans(c.pauses)) if (a >= from && a < to) to += b - a;
      out.push({
        name: "Their report", end: duration(told),
        bars: pieces(from, Math.min(to, last), spans(c.pauses), Infinity).map(bar),
      });
    }
    out.push({
      name: "Contract clock", end: clock.minutes === null ? "never reached us" : duration(clock.minutes),
      bars: pieces(start, stop, spans(c.counted_pauses), limit).map(bar),
    });
    const contained = counted.find((e) => e.event === "contained");
    if (contained && c.escalate?.stopped_at && at(contained.time) > stop) {
      out.push({
        name: "Our side", end: duration(c.contained_minutes ?? 0),
        bars: [bar({ kind: "us", from: stop, to: at(contained.time) })],
      });
    }
  }
  const gap = Math.min(5, 100 / counted.length);
  let free = 0;
  const marks = c.events.map((e, i) => ({ n: i + 1, e, left: x(at(e.time)) })).filter((m) => m.e.proof !== "claimed")
    .map((m) => {
      const left = Math.min(Math.max(m.left, free), 100);
      free = left + gap;
      return { ...m, left };
    });
  for (let i = marks.length - 1, room = 100; i >= 0; i--, room -= gap) marks[i].left = Math.min(marks[i].left, room);
  return { lanes: out, marks, span: Math.round((last - zero) / 60_000) };
}

/** A spreadsheet runs a cell that starts with one of these characters, and case text comes from outside. */
export function csvCell(value: string | number | null): string {
  const s = String(value ?? "");
  const safe = typeof value === "string" && /^[=+\-@\t\r]/.test(s) ? `'${s}` : s;
  return /[",\n\r]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe;
}

export function claimCsv(cases: Case[]): string {
  const head = ["case", "alert_type", "severity", "reported_escalate_minutes", "contract_triage_minutes",
    "triage_limit", "contract_escalate_minutes", "escalate_limit", "reason"];
  const rows = cases.filter((c) => c.outcome === "contest").map((c) => [
    c.id, c.alert_type, c.severity, c.reported.escalate, c.triage?.minutes ?? null, c.triage?.limit ?? null,
    c.escalate?.minutes ?? null, c.escalate?.limit ?? null, c.why.map((w) => w.text).join(" ")]);
  return [head, ...rows].map((r) => r.map(csvCell).join(",")).join("\r\n");
}
