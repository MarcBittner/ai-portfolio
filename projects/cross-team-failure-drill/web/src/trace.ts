import type { Call, Design, Service } from "./design";
import { backoff, usable, type Drill, type Status } from "./engine";

export interface Span {
  from: string; to: string; attempt: number; start: number;
  /** When the callee is done. Infinity when it never answers. */
  end: number;
  /** When the caller stopped waiting, if it did. */
  gaveUp: number | null;
  /** From here on nobody up the line waits for this work. */
  wastedFrom: number; status: Status; kind: "call" | "fallback"; label: string;
}
export interface Trace { spans: Span[]; end: number; status: Status; effects: Map<string, number>; calls: Map<string, number>; gives: string[]; cut: boolean }

const SPAN_LIMIT = 4000;

/**
 * Plays one request call by call, with real request keys. It shares no counting with engine.ts on purpose:
 * the tests hold the two against each other on random designs.
 */
export function play(d: Design, drill: Drill): Trace {
  const by = new Map(d.services.map((s) => [s.name, s]));
  const spans: Span[] = [], keys = new Map<string, Set<string>>(), calls = new Map<string, number>(), gives = new Set<string>();
  let serial = 0, blipLeft = drill.mode === "blip", cut = false;

  function invoke(s: Service, start: number, key: string): { end: number; status: Status; from: number } {
    const from = spans.length;
    if (!s.calls.length) {
      calls.set(s.name, (calls.get(s.name) ?? 0) + 1);
      const hit = drill.leaf === s.name, fails = hit && (drill.mode === "error" || blipLeft);
      if (fails) { blipLeft = false; return { end: start + s.error_ms, status: 2, from }; }
      if (s.effect) {
        const set = keys.get(s.name) ?? new Set<string>();
        set.add(s.dedupes ? key : `once-${serial++}`);
        keys.set(s.name, set);
      }
      return { end: hit && drill.mode === "hang" ? Infinity : start + s.p99_ms, status: 0, from };
    }
    let t = start + s.work_ms, status: Status = 0;
    for (let i = 0; i < s.calls.length;) {
      const group: Call[] = [s.calls[i++]];
      while (i < s.calls.length && s.calls[i].parallel) group.push(s.calls[i++]);
      const ends = group.map((c) => send(s, c, t, key));
      const failed = ends.filter((e) => e.status === 2);
      if (failed.length) return { end: Math.min(...failed.map((e) => e.end)), status: 2, from };
      t = Math.max(...ends.map((e) => e.end));
      if (ends.some((e) => e.status === 1)) status = 1;
    }
    return { end: t, status, from };
  }

  function send(s: Service, c: Call, start: number, key: string): { end: number; status: Status } {
    let t = start;
    for (let attempt = 1; attempt <= c.attempts; attempt++) {
      const childKey = c.forwards_key ? `${key}/${s.name}>${c.to}` : `new-${serial++}`;
      const at = spans.length, span: Span = { from: s.name, to: c.to, attempt, start: t, end: 0, gaveUp: null, wastedFrom: Infinity, status: 0, kind: "call", label: "" };
      if (spans.length < SPAN_LIMIT) spans.push(span); else cut = true;
      const r = invoke(by.get(c.to)!, t, childKey);
      span.end = r.end;
      span.status = r.status;
      if (r.end <= t + c.timeout_ms) {
        t = r.end;
        if (r.status < 2) return { end: t, status: r.status };
      } else {
        t += c.timeout_ms;
        span.gaveUp = t;
        for (let k = at; k < spans.length; k++) spans[k].wastedFrom = Math.min(spans[k].wastedFrom, t);
      }
      if (attempt < c.attempts) t += backoff(c, attempt);
    }
    if (!usable(c, d.journey.eval_floor_pct)) return { end: t, status: 2 };
    const f = c.fallback!;
    gives.add(f.gives);
    if (spans.length < SPAN_LIMIT) spans.push({ from: s.name, to: c.to, attempt: 0, start: t, end: t + f.ms, gaveUp: null, wastedFrom: Infinity, status: 1, kind: "fallback", label: f.gives });
    return { end: t + f.ms, status: 1 };
  }

  const r = invoke(by.get(d.journey.entry)!, 0, "request");
  for (const s of spans) s.wastedFrom = Math.min(s.wastedFrom, r.end);
  return { spans, end: r.end, status: r.status, effects: new Map([...keys].map(([k, v]) => [k, v.size])), calls, gives: [...gives], cut };
}
