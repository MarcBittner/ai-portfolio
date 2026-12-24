import { useEffect, useRef, useState } from "react";
import type { Replay, Settings } from "./types";
import { END, START, usd } from "./view";

const COLORS = ["var(--even)", "var(--learner)", "var(--aware)"];

export function Chart({ r, s }: { r: Replay; s: Settings }) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(640);
  const [at, setAt] = useState<number | null>(null);
  useEffect(() => {
    const o = new ResizeObserver(([e]) => setWidth(Math.max(260, e.contentRect.width)));
    o.observe(box.current!);
    return () => o.disconnect();
  }, []);

  const h = 230, left = 34, right = 10, top = 30, bottom = 24;
  const max = Math.ceil(Math.max(...r.policies.flatMap((p) => p.revenue)) / 5) * 5;
  const x = (m: number) => left + ((width - left - right) * m) / 59;
  const y = (v: number) => h - bottom - ((h - top - bottom) * v) / max;
  const line = (v: number[]) => v.map((q, m) => `${m ? "L" : "M"}${x(m).toFixed(1)},${y(q).toFixed(1)}`).join("");
  const move = (clientX: number) => {
    const m = Math.round(((clientX - box.current!.getBoundingClientRect().left - left) / (width - left - right)) * 59);
    setAt(Math.min(r.minutes - 1, Math.max(0, m)));
  };
  const marks = s.incident === "none" ? [] : [{ m: START, t: s.incident === "sdk" ? "config pushed" : "buyer pauses" }, ...(r.minutes > END ? [{ m: END, t: s.incident === "sdk" ? "rolled back" : "buyer resumes" }] : [])];
  const shown = at ?? r.minutes - 1;

  return (
    <figure>
      <figcaption>
        <strong>Revenue per minute</strong> <span className="muted">{at === null ? "now" : `minute ${at + 1}`}</span>
        <span className="legend">
          {[2, 1, 0].map((i) => (
            <span key={i}><i style={{ background: COLORS[i] }} />{r.policies[i].name} <b>{usd(r.policies[i].revenue[shown] ?? 0)}</b></span>
          ))}
        </span>
      </figcaption>
      <div ref={box} className="chart" onPointerMove={(e) => move(e.clientX)} onPointerLeave={() => setAt(null)}>
        <svg width={width} height={h} role="img" aria-label={`Revenue per minute for ${r.minutes} minutes under three ways to use the cap`}>
          {[0, 5, 10, 15, 20, 25, 30].filter((v) => v <= max).map((v) => (
            <g key={v}><line x1={left} x2={width - right} y1={y(v)} y2={y(v)} className="grid" /><text x={left - 6} y={y(v) + 4} textAnchor="end">${v}</text></g>
          ))}
          {[0, 10, 20, 30, 40, 50, 59].map((m) => <text key={m} x={x(m)} y={h - 6} textAnchor="middle">{m === 59 ? "60" : m}</text>)}
          {marks.map((k) => (
            <g key={k.m}><line x1={x(k.m)} x2={x(k.m)} y1={top - 8} y2={h - bottom} className="mark" /><text x={x(k.m) + 4} y={top - 12} className="marktext">{k.t}</text></g>
          ))}
          <path d={line(r.policies[0].revenue)} stroke={COLORS[0]} strokeWidth={2} />
          <path d={line(r.policies[1].revenue)} stroke={COLORS[1]} strokeWidth={5} />
          <path d={line(r.policies[2].revenue)} stroke={COLORS[2]} strokeWidth={2} />
          {at !== null && <line x1={x(at)} x2={x(at)} y1={top} y2={h - bottom} className="cross" />}
        </svg>
      </div>
      <p className="muted small">
        Even throttle sends a random share. The bid-rate learner sends what earned most so far. The signal-aware shaper does the same, but it counts requests that lack a signal the buyer needs apart from complete ones.
        {s.incident === "none" ? " Until something breaks, both do the same, so the blue line lies on the orange one." : ""}
      </p>
    </figure>
  );
}
