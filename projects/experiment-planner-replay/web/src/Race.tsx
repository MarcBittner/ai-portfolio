import { useEffect, useRef, useState } from "react";
import type { Card, Now, Opened } from "./types";
import { ticks } from "./view";

const H = 300, L = 40, T = 34, B = 38;

/** Best allowed result so far, week by week. The agents' line grows as the replay goes on. */
export function Race({ opened, now, leaked }: { opened: Opened; now: Now; leaked: boolean }) {
  const box = useRef<HTMLDivElement>(null);
  const [W, setW] = useState(660);
  useEffect(() => {
    const watch = new ResizeObserver(([e]) => setW(Math.max(260, Math.round(e.contentRect.width))));
    watch.observe(box.current!);
    return () => watch.disconnect();
  }, []);
  // No room for names beside the lines on a phone, so they stand above the chart.
  const narrow = W < 480, R = narrow ? 12 : 120;
  const card: Card = opened.card;
  const lines = [
    { name: "The team", color: "var(--team)", line: opened.team.line },
    { name: "Optimizer alone", color: "var(--opt)", line: opened.optimizer.line },
    { name: leaked ? "Agents, leaked" : "Agents", color: "var(--agents)", line: now.line },
  ];
  const all = lines.flatMap((l) => l.line).filter((v): v is number => v !== null).concat(card.target);
  const low = Math.min(...all), high = Math.max(...all), pad = (high - low || 1) * 0.08;
  const last = Math.max(...lines.map((l) => l.line.length), 2);
  const x = (week: number) => L + ((week - 1) / (last - 1)) * (W - L - R);
  const y = (v: number) => T + (1 - (v - low + pad) / (high - low + 2 * pad)) * (H - T - B);
  const ends = lines.map((l, i) => {
    const at = l.line.length;
    return { i, at, v: l.line[at - 1] ?? null };
  }).filter((e) => e.v !== null);
  // Names that would sit on each other are moved apart.
  const label = new Map<number, number>();
  const placed: { at: number; y: number }[] = [];
  for (const e of [...ends].sort((a, b) => y(a.v!) - y(b.v!))) {
    let at = y(e.v!) - 8;
    for (const p of placed) if (Math.abs(x(p.at) - x(e.at)) < 110 && at < p.y + 17) at = p.y + 17;
    placed.push({ at: e.at, y: at });
    label.set(e.i, at);
  }
  return (
    <div ref={box}>
    {narrow && <div className="key">{lines.map((l) => <span key={l.name}><i className="k line" style={{ background: l.color }} /> {l.name}</span>)}</div>}
    <svg viewBox={`0 0 ${W} ${H}`} role="img" className="race"
      aria-label={lines.map((l) => `${l.name}: ${l.line.map((v) => v ?? "none").join(", ")}`).join(". ")}>
      {ticks(low - pad, high + pad).map((v) => (
        <g key={v}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} className="gridline" /><text x={L - 8} y={y(v) + 4} textAnchor="end">{v}</text></g>
      ))}
      {ticks(1, last, 8).filter(Number.isInteger).map((w) => <text key={w} x={x(w)} y={H - B + 20} textAnchor="middle">{w}</text>)}
      <text x={x(1)} y={H - 2}>Week</text>
      <text x={0} y={12}>{`Best ${card.result_name} so far${card.kept === null ? "" : " within the limit"}`}</text>
      <line x1={L} x2={W - R} y1={y(card.target)} y2={y(card.target)} className="target" />
      <text x={L + 4} y={y(card.target) - 6} className="strong">Target {card.target}</text>
      {lines.map((l, i) => {
        const points = l.line.map((v, w) => ({ v, w: w + 1 })).filter((p): p is { v: number; w: number } => p.v !== null);
        if (!points.length) return null;
        const end = points[points.length - 1];
        const path = points.map((p, n) => (n ? `H${x(p.w)}V${y(p.v)}` : `M${x(p.w)},${y(p.v)}`)).join("");
        return (
          <g key={l.name}>
            <path d={path} fill="none" stroke={l.color} strokeWidth={i === 2 ? 3 : 2} strokeLinejoin="round" />
            {points.map((p) => (
              <circle key={p.w} cx={x(p.w)} cy={y(p.v)} r={p.w === end.w ? 5 : 3} fill={l.color} stroke="#fff" strokeWidth={p.w === end.w ? 2 : 0}>
                <title>{`${l.name}, week ${p.w}: ${p.v}`}</title>
              </circle>
            ))}
          </g>
        );
      })}
      {!narrow && ends.map((e) => <text key={e.i} x={x(e.at) + 9} y={label.get(e.i)! + 4} className="strong">{lines[e.i].name}</text>)}
    </svg>
    </div>
  );
}
