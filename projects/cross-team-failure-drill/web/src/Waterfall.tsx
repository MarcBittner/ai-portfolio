import { useState } from "react";
import type { Design } from "./design";
import type { DrillResult } from "./rules";
import { secs } from "./rules";
import { play, type Span } from "./trace";

interface Row { key: string; to: string; from: string; team: string; depth: number; spans: Span[]; lanes: number; lane: number[]; note: string; over: boolean }

const count = (n: number) => `${n} ${n === 1 ? "call" : "calls"}`;
const shownEnd = (s: Span) => (s.end === Infinity ? s.gaveUp ?? s.start : s.end);

export function describeSpan(s: Span): string {
  if (s.kind === "fallback") return `Fallback in ${s.from}: ${s.label}, ready at ${secs(s.end)}${s.end > s.wastedFrom ? ". Nobody was waiting any more" : ""}`;
  const how = s.gaveUp !== null
    ? `${s.from} gave up at ${secs(s.gaveUp)}${s.end === Infinity ? ", no answer ever came" : `, the work went on until ${secs(s.end)}`}`
    : s.status === 2 ? `error at ${secs(s.end)}` : `${s.status ? "fallback answer" : "answer"} at ${secs(s.end)}`;
  return `${s.from} to ${s.to}, try ${s.attempt}, sent at ${secs(s.start)}: ${how}${s.start >= s.wastedFrom ? ". Nobody was waiting any more" : ""}`;
}

function toRows(d: Design, spans: Span[], stats: Map<string, { note: string; over: boolean }>): Row[] {
  const by = new Map(d.services.map((s) => [s.name, s])), rows: Row[] = [], seen = new Set<string>();
  const visit = (name: string, depth: number) => {
    for (const c of by.get(name)!.calls) {
      const key = `${name}>${c.to}`;
      if (seen.has(key)) continue;
      seen.add(key);
      const mine = spans.filter((s) => s.from === name && s.to === c.to).sort((a, b) => a.start - b.start), free: number[] = [];
      const lane = mine.map((s) => {
        let i = free.findIndex((t) => t <= s.start);
        if (i < 0) i = free.push(0) - 1;
        free[i] = shownEnd(s);
        return i;
      });
      rows.push({ key, from: name, to: c.to, team: by.get(c.to)!.team, depth, spans: mine, lane, lanes: Math.max(1, free.length), ...(stats.get(c.to) ?? { note: count(mine.filter((s) => s.kind === "call").length), over: false }) });
      visit(c.to, depth + 1);
    }
  };
  visit(d.journey.entry, 0);
  return rows;
}

export function Waterfall({ design, result }: { design: Design; result: DrillResult }) {
  const [tip, setTip] = useState("");
  const t = play(design, result.drill), promise = design.journey.promise_ms;
  const stats = new Map(design.services.filter((s) => !s.calls.length).map((s) => {
    const n = t.calls.get(s.name) ?? 0, load = n * design.journey.requests_per_s;
    const paid = t.effects.get(s.name) ?? 0;
    return [s.name, { note: `${count(n)}${s.effect ? `, ${paid} ordered` : ""}`, over: load > s.capacity_rps || paid > 1 }];
  }));
  const rows = toRows(design, t.spans, stats);
  const max = Math.max(promise, t.end, ...t.spans.map(shownEnd)) * 1.04;
  const x = (ms: number) => `${(100 * ms) / max}%`;
  const step = [100, 250, 500, 1000, 2500, 5000, 10_000, 20_000, 50_000, 100_000, 250_000, 500_000, 1e6, 2.5e6, 5e6].find((s) => max / s <= 7) ?? max;
  const ticks = Array.from({ length: Math.floor(max / step) + 1 }, (_, i) => i * step);
  const lines = <><i className="line promise" style={{ left: x(promise) }} /><i className="line end" style={{ left: x(t.end) }} /></>;
  const flag = (ms: number) => (ms / max > 0.6 ? { right: `${100 - (100 * ms) / max}%` } : { left: x(ms) });

  return (
    <div className="wf">
      <div className="wf-row wf-flags">
        <span />
        <div className="wf-plot">
          <b className="flag end" style={{ ...flag(t.end), top: 0 }}>{["Full answer", "Fallback answer", "Error"][t.status]} at {secs(t.end)}</b>
          <b className="flag promise" style={{ ...flag(promise), top: 18 }}>Promise {secs(promise)}</b>
          {lines}
        </div>
        <span />
      </div>
      {rows.map((r) => (
        <div className="wf-row" key={r.key}>
          <div className="wf-name" style={{ paddingLeft: r.depth * 12 }}><b>{r.to}</b><small>{r.team}</small></div>
          <div className="wf-plot" style={{ height: Math.max(26, r.lanes * 11 + 8) }}>
            {lines}
            {r.spans.map((s, i) => {
              const end = shownEnd(s), waited = Math.max(s.start, Math.min(end, s.gaveUp ?? Infinity, s.wastedFrom));
              const h = r.lanes === 1 ? 14 : 9, top = 4 + r.lane[i] * 11 + (r.lanes === 1 ? 2 : 0);
              const bad = s.gaveUp !== null || s.status === 2;
              const text = describeSpan(s);
              return (
                <span key={i} className="bar" tabIndex={0} role="img" aria-label={text} style={{ left: x(s.start), width: x(end - s.start), top, height: h }}
                  onMouseEnter={() => setTip(text)} onMouseLeave={() => setTip("")} onFocus={() => setTip(text)} onBlur={() => setTip("")}>
                  <i className={s.kind === "fallback" ? "fb" : bad ? "bad" : "ok"} style={{ width: `${end > s.start ? (100 * (waited - s.start)) / (end - s.start) : 100}%` }} />
                  <i className="waste" />
                </span>
              );
            })}
          </div>
          <span className={r.over ? "wf-note over" : "wf-note"}>{r.note}</span>
        </div>
      ))}
      <div className="wf-row wf-axis">
        <span />
        <div className="wf-plot">{ticks.map((v) => <small key={v} style={{ left: x(v) }}>{v / 1000} s</small>)}</div>
        <span />
      </div>
      <p className="tip" aria-live="polite">{tip || "Point at a bar to read what happened."}</p>
      <ul className="legend">
        <li><i className="ok" />Answered</li><li><i className="bad" />Timed out or error</li><li><i className="fb" />Fallback</li><li><i className="waste" />Work nobody waits for</li>
      </ul>
      <details>
        <summary>The same run as a list</summary>
        <ol className="events">{t.spans.slice(0, 200).map((s, i) => <li key={i}>{describeSpan(s)}</li>)}</ol>
        {(t.spans.length > 200 || t.cut) && <p>Only the first 200 steps are listed.</p>}
      </details>
    </div>
  );
}
