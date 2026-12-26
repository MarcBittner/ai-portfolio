import { useLayoutEffect, useRef, useState } from "react";
import { MILESTONES, daysBetween, type Inputs, type MilestoneId, type System } from "./model";
import type { Plan, Row } from "./plan";
import { day, weeks } from "./words";

export interface Scale { end: number; at: (week: number) => string }
export function scaleOf(plan: Plan, x: Inputs, monday: string): Scale {
  const last = Math.max(...plan.rows.map((r) => r.live), ...MILESTONES.map(([id]) => daysBetween(monday, x.dates[id]) / 7), 4);
  const end = last * 1.02;
  return { end, at: (w) => `${(Math.min(Math.max(w, 0), end) / end) * 100}%` };
}

const Bar = ({ from, to, kind, scale, title }: { from: number; to: number; kind: string; scale: Scale; title: string }) =>
  to > from ? <span className={`bar ${kind}`} title={title} style={{ left: scale.at(from), width: `calc(${scale.at(to)} - ${scale.at(from)} - 1px)` }} /> : null;

export function Track({ r, s, scale, monday, readout }: { r: Row; s: System; scale: Scale; monday: string; readout: number }) {
  const span = (label: string, from: number, len: number) => `${label}: ${day(monday, from)}, ${weeks(len)}`;
  return (
    <span className="track" role="img" aria-label={`${s.name}: sign ${day(monday, r.sign)}, live ${day(monday, r.live)}`}>
      <span className="result" style={{ left: scale.at(readout) }} />
      <Bar kind="choose" from={r.choose} to={r.sign} scale={scale} title={span("Choose and audit the vendor", r.choose, s.choose)} />
      <Bar kind="build" from={r.build} to={r.build + s.build} scale={scale} title={span("Build", r.build, s.build)} />
      <Bar kind="validate" from={r.validate} to={r.validate + s.validate} scale={scale} title={span("Validate", r.validate, s.validate)} />
      <Bar kind="train" from={r.train} to={r.live} scale={scale} title={span("Train", r.train, s.train)} />
      <span className="signing" style={{ left: scale.at(r.sign) }} title={`Sign: ${day(monday, r.sign)}`} />
    </span>
  );
}

const SHORT: Record<MilestoneId, string> = {
  lock: "Database lock", readout: "Trial result", submission: "Filing", inspection: "Inspection", approval: "Approval", launch: "Launch", sox: "SOX tests",
};

/** Dates along the top. Names that would collide go to the next free line. */
export function Axis({ x, scale, monday }: { x: Inputs; scale: Scale; monday: string }) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(600);
  useLayoutEffect(() => {
    const watch = new ResizeObserver(([e]) => setWidth(e.contentRect.width || 600));
    watch.observe(box.current!);
    return () => watch.disconnect();
  }, []);
  const marks = MILESTONES.map(([id]) => ({ id, week: daysBetween(monday, x.dates[id]) / 7 })).filter((m) => m.week >= 0).sort((a, b) => a.week - b.week);
  const lines: number[] = [];
  const placed = marks.map((m) => {
    const px = (m.week / scale.end) * width;
    const long = SHORT[m.id].length * 7.2 + 8;
    const right = px + long > width;
    const from = right ? px - long : px;
    let line = lines.findIndex((e) => e <= from);
    if (line < 0) line = lines.push(0) - 1;
    lines[line] = from + long;
    return { ...m, px, right, line };
  });
  return (
    <div className="axis" ref={box} style={{ height: lines.length * 15 }} aria-hidden="true">
      {placed.map((m) => (
        <span key={m.id} className={`mark ${m.id === "readout" ? "is-result" : ""} ${m.right ? "right" : ""}`}
          style={{ [m.right ? "right" : "left"]: m.right ? width - m.px : m.px, top: m.line * 15 }}>{SHORT[m.id]}</span>
      ))}
    </div>
  );
}
