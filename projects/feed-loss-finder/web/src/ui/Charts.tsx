import { useEffect, useRef, useState, type PointerEvent } from "react";
import type { Report } from "../engine/diagnose";

const n = (x: number) => Math.round(x).toLocaleString("en-US");
const HEIGHT = 230;
const PAD = { left: 48, right: 12, top: 26, bottom: 34 };

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, set] = useState(560);
  useEffect(() => {
    const watch = new ResizeObserver(([e]) => set(Math.max(240, e.contentRect.width)));
    watch.observe(ref.current!);
    return () => watch.disconnect();
  }, []);
  return [ref, width] as const;
}

/** A round step that gives three to five ticks. */
function ticks(max: number): number[] {
  const raw = Math.max(1, max) / 4;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * power).find((s) => s >= raw)!;
  return Array.from({ length: Math.floor(max / step) + 1 }, (_, i) => i * step);
}

const cap = (x: number, y: number, w: number, h: number) => {
  const r = Math.min(4, w / 2, h);
  return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
};

function Axis({ width, top, y, unit }: { width: number; top: number; y: (v: number) => number; unit: string }) {
  return (
    <g className="axis">
      {ticks(top).map((v) => (
        <g key={v}>
          <line x1={PAD.left} x2={width - PAD.right} y1={y(v)} y2={y(v)} className={v ? "grid" : "base"} />
          <text x={PAD.left - 6} y={y(v) + 4} textAnchor="end">{n(v)}</text>
        </g>
      ))}
      <text x={4} y={12}>{unit}</text>
    </g>
  );
}

function Tip({ x, width, lines }: { x: number; width: number; lines: string[] }) {
  return (
    <div className="tip" style={x > width / 2 ? { right: width - x + 10 } : { left: x + 10 }}>
      {lines.map((l, i) => <div key={i}>{l}</div>)}
    </div>
  );
}

const Legend = ({ lost, sent }: { lost: string; sent: string }) => (
  <div className="legend"><span><i className="dot arrived" />{sent}</span><span><i className="dot lost" />{lost}</span></div>
);

export function SizeChart({ r }: { r: Report }) {
  const [ref, width] = useWidth();
  const [at, hover] = useState<number | null>(null);
  const largest = r.match.sent.reduce((m, p) => Math.max(m, p.udp.size), 0);
  const step = largest > 3000 ? 500 : 100;
  const bins = Array.from({ length: Math.floor(largest / step) + 1 }, () => ({ arrived: 0, lost: 0 }));
  r.match.sent.forEach((p) => bins[Math.floor(p.udp.size / step)][p.arrival === null ? "lost" : "arrived"]++);
  const top = Math.max(...bins.map((b) => b.arrived + b.lost)) * 1.08;
  const slot = (width - PAD.left - PAD.right) / bins.length;
  const bar = Math.min(24, slot - 2);
  const y = (v: number) => HEIGHT - PAD.bottom - (v / top) * (HEIGHT - PAD.top - PAD.bottom);
  const xOf = (size: number) => PAD.left + (size / step) * slot;
  const move = (e: PointerEvent<SVGSVGElement>) => {
    const k = Math.floor((e.clientX - e.currentTarget.getBoundingClientRect().left - PAD.left) / slot);
    hover(k >= 0 && k < bins.length ? k : null);
  };
  const every = Math.ceil(44 / slot);
  return (
    <figure ref={ref}>
      <figcaption>Packets by size: which ones arrived</figcaption>
      <Legend sent="arrived" lost="lost on the way" />
      <div className="plot">
        <svg width={width} height={HEIGHT} role="img" aria-label="Packets by size, arrived and lost" onPointerMove={move} onPointerDown={move} onPointerLeave={() => hover(null)}>
          <Axis width={width} top={top} y={y} unit="packets" />
          {bins.map((b, k) => {
            const x = PAD.left + k * slot + (slot - bar) / 2;
            const low = y(0) - y(b.arrived);
            const high = y(0) - y(b.lost);
            return (
              <g key={k} opacity={at === null || at === k ? 1 : 0.55}>
                {b.arrived > 0 && <path d={b.lost ? `M${x},${y(0)}V${y(b.arrived)}H${x + bar}V${y(0)}Z` : cap(x, y(b.arrived), bar, low)} className="arrived" />}
                {b.lost > 0 && <path d={cap(x, y(b.arrived + b.lost), bar, Math.max(1, high - (b.arrived ? 2 : 0)))} className="lost" />}
                {k % every === 0 && <text x={PAD.left + k * slot} y={HEIGHT - 16} textAnchor="middle" className="tick">{n(k * step)}</text>}
              </g>
            );
          })}
          {r.size && (
            <g>
              <line x1={xOf(r.size.passes)} x2={xOf(r.size.passes)} y1={PAD.top - 6} y2={y(0)} className="limit" />
              <text x={xOf(r.size.passes) - 6} y={PAD.top + 2} textAnchor="end" className="limitLabel">largest to arrive: {n(r.size.passes)}</text>
            </g>
          )}
          <text x={width - PAD.right} y={HEIGHT - 2} textAnchor="end" className="tick">IP packet size, bytes</text>
        </svg>
        {at !== null && <Tip x={PAD.left + (at + 0.5) * slot} width={width} lines={[`${n(at * step)} to ${n((at + 1) * step - 1)} bytes`, `${n(bins[at].arrived)} arrived`, `${n(bins[at].lost)} lost`]} />}
      </div>
    </figure>
  );
}

export function TimeChart({ r }: { r: Report }) {
  const [ref, width] = useWidth();
  const [at, hover] = useState<number | null>(null);
  const step = Math.max(0.5, Math.ceil((r.seconds / 60) * 2) / 2);
  const bins = Array.from({ length: Math.max(1, Math.floor(r.seconds / step)) }, () => ({ sent: 0, arrived: 0, lost: 0, before: 0 }));
  const bin = (t: number) => bins[Math.min(bins.length - 1, Math.max(0, Math.floor((t - r.start) / step)))];
  // The remainder of the last step is left out of the lines: a part of a step would look like a drop in rate.
  const inside = (t: number) => t - r.start < bins.length * step;
  for (const p of r.match.sent) {
    const kbit = (p.udp.size * 8) / 1000 / step;
    if (inside(p.udp.t)) bin(p.udp.t).sent += kbit;
    if (p.arrival !== null && inside(p.arrival)) bin(p.arrival).arrived += kbit;
    if (p.arrival === null) bin(p.udp.t).lost++;
  }
  for (const g of r.match.gaps) bin(g.t).before++;
  const top = Math.max(...bins.map((b) => Math.max(b.sent, b.arrived)), r.rate?.kbps ?? 0) * 1.12;
  const base = HEIGHT - PAD.bottom - 16;
  const x = (k: number) => PAD.left + ((k + 0.5) / bins.length) * (width - PAD.left - PAD.right);
  const xt = (t: number) => PAD.left + (t / (bins.length * step)) * (width - PAD.left - PAD.right);
  const y = (v: number) => base - (v / top) * (base - PAD.top);
  const line = (key: "sent" | "arrived") => bins.map((b, k) => `${k ? "L" : "M"}${x(k)},${y(b[key])}`).join("");
  const move = (e: PointerEvent<SVGSVGElement>) => {
    const k = Math.floor(((e.clientX - e.currentTarget.getBoundingClientRect().left - PAD.left) / (width - PAD.left - PAD.right)) * bins.length);
    hover(k >= 0 && k < bins.length ? k : null);
  };
  const marks = [
    ...r.match.sent.flatMap((p) => (p.arrival === null ? [p.udp.t - r.start] : [])), ...r.match.gaps.map((g) => g.t - r.start),
  ].filter((t) => t <= bins.length * step);
  const shownMarks = [...new Set(marks.map((t) => Math.round(xt(t))))];
  const total = bins.length * step;
  return (
    <figure ref={ref}>
      <figcaption>Feed over time: sent and arrived</figcaption>
      <div className="legend">
        <span><i className="stroke sent" />sent</span><span><i className="stroke arrived" />arrived</span>
        <span><i className="dot lost" />{r.finding === "before" ? "already missing at the camera side" : "lost packets"}</span>
      </div>
      <div className="plot">
        <svg width={width} height={HEIGHT} role="img" aria-label="Rate of the feed over time, sent and arrived" onPointerMove={move} onPointerDown={move} onPointerLeave={() => hover(null)}>
          {r.outages.map((o, k) => <rect key={k} x={xt(o.from)} width={Math.max(3, xt(o.to) - xt(o.from))} y={PAD.top} height={base - PAD.top} className="outage" />)}
          <Axis width={width} top={top} y={y} unit="kbit/s" />
          {r.rate && (
            <g>
              <line x1={PAD.left} x2={width - PAD.right} y1={y(r.rate.kbps)} y2={y(r.rate.kbps)} className="limit" />
              <text x={width - PAD.right} y={y(r.rate.kbps) + 16} textAnchor="end" className="limitLabel">link rate: {n(r.rate.kbps)}</text>
            </g>
          )}
          <path d={line("sent")} className="line sent" />
          <path d={line("arrived")} className="line arrived" />
          {shownMarks.map((m) => <line key={m} x1={m} x2={m} y1={base + 5} y2={base + 14} className="mark" />)}
          {at !== null && <line x1={x(at)} x2={x(at)} y1={PAD.top} y2={base} className="cross" />}
          {ticks(total).map((t) => <text key={t} x={xt(t)} y={HEIGHT - 16} textAnchor="middle" className="tick">{t}</text>)}
          <text x={width - PAD.right} y={HEIGHT - 2} textAnchor="end" className="tick">seconds</text>
        </svg>
        {at !== null && (
          <Tip x={x(at)} width={width} lines={[
            `${(at * step).toFixed(1)} to ${((at + 1) * step).toFixed(1)} s`, `sent ${n(bins[at].sent)} kbit/s`, `arrived ${n(bins[at].arrived)} kbit/s`,
            `${n(bins[at].lost)} lost`, ...(bins[at].before ? [`${n(bins[at].before)} missing before`] : []),
          ]} />
        )}
      </div>
    </figure>
  );
}
