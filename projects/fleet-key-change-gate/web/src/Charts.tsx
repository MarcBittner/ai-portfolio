import { useState } from "react";
import { clock } from "./logic";

const W = 640;
const H = 170;
const pad = { l: 34, r: 34, t: 12, b: 22 };

/** Sensors sending over time. The line starts at zero, because an outage is a share of the whole fleet. */
export function Sending({ history, total, marks }: { history: { at: string; value: number }[]; total: number; marks: { at: string; text: string }[] }) {
  const [at, setAt] = useState<number | null>(null);
  if (history.length < 2) return <p className="muted">The line starts with the first numbers from the gateway.</p>;
  const t = history.map((p) => Date.parse(p.at));
  const [t0, t1] = [t[0], t[t.length - 1]];
  const x = (ms: number) => pad.l + ((ms - t0) / Math.max(1, t1 - t0)) * (W - pad.l - pad.r);
  const y = (v: number) => H - pad.b - (v / total) * (H - pad.t - pad.b);
  const last = history[history.length - 1];
  const shown = at === null || at >= history.length ? null : history[at];
  const nearest = (clientX: number, box: DOMRect) => {
    const want = t0 + (((clientX - box.left) / box.width) * W - pad.l) / (W - pad.l - pad.r) * (t1 - t0);
    let best = 0;
    t.forEach((v, i) => {
      if (Math.abs(v - want) < Math.abs(t[best] - want)) best = i;
    });
    setAt(best);
  };
  return (
    <figure className="chart">
      <figcaption>Sensors sending, out of {total}</figcaption>
      <div className="plot">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Sensors sending: now ${last.value} of ${total}, lowest ${Math.min(...history.map((p) => p.value))} in the time shown.`}
          onPointerMove={(e) => nearest(e.clientX, e.currentTarget.getBoundingClientRect())} onPointerLeave={() => setAt(null)}>
          {[0, total / 2, total].map((v) => (
            <g key={v}>
              <line className="grid" x1={pad.l} x2={W - pad.r} y1={y(v)} y2={y(v)} />
              <text className="axis" x={pad.l - 6} y={y(v) + 4} textAnchor="end">{v}</text>
            </g>
          ))}
          {marks.filter((m) => Date.parse(m.at) >= t0 && Date.parse(m.at) <= t1).map((m) => (
            <line key={m.at + m.text} className="mark" x1={x(Date.parse(m.at))} x2={x(Date.parse(m.at))} y1={pad.t} y2={H - pad.b}><title>{m.text}</title></line>
          ))}
          <text className="axis" x={pad.l} y={H - 5}>{clock(history[0].at)}</text>
          <text className="axis" x={W - pad.r} y={H - 5} textAnchor="end">{clock(last.at)} UTC</text>
          <polyline className="line" points={history.map((p, i) => `${x(t[i]).toFixed(1)},${y(p.value).toFixed(1)}`).join(" ")} />
          <circle className="dot" cx={x(t1)} cy={y(last.value)} r="4" />
          <text className="value" x={x(t1) + 8} y={y(last.value) + 4}>{last.value}</text>
          {shown && <>
            <line className="cross" x1={x(Date.parse(shown.at))} x2={x(Date.parse(shown.at))} y1={pad.t} y2={H - pad.b} />
            <circle className="dot" cx={x(Date.parse(shown.at))} cy={y(shown.value)} r="4" />
          </>}
        </svg>
        {shown && <Tip left={(x(Date.parse(shown.at)) / W) * 100} value={`${shown.value} of ${total}`} label={`${clock(shown.at)} UTC`} />}
      </div>
    </figure>
  );
}

/** How many sensors came back in each second after the first one. */
export function Returns({ returns, throttled }: { returns: number[]; throttled: number }) {
  const [at, setAt] = useState<number | null>(null);
  if (returns.length === 0) return null;
  const top = Math.max(...returns, 1);
  const step = (W - pad.l - pad.r) / Math.max(returns.length, 12);
  const y = (v: number) => H - pad.b - (v / top) * (H - pad.t - pad.b - 12);
  const peak = returns.indexOf(top);
  return (
    <figure className="chart">
      <figcaption>Sensors back in each second, from the first one on. Told to wait with 429: {throttled}</figcaption>
      <div className="plot">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Sensors back in each second: ${returns.join(", ")}`} onPointerLeave={() => setAt(null)}>
          <line className="grid" x1={pad.l} x2={W - pad.r} y1={y(0)} y2={y(0)} />
          {returns.map((v, i) => (
            <g key={i} onPointerMove={() => setAt(i)}>
              <rect x={pad.l + i * step} y={pad.t} width={step} height={H - pad.t - pad.b} fill="transparent" />
              {v > 0 && <path className={at === i ? "bar on" : "bar"} d={column(pad.l + i * step + 1, y(v), Math.min(24, step - 2), y(0))} />}
            </g>
          ))}
          <text className="value" x={pad.l + peak * step + 1 + Math.min(24, step - 2) / 2} y={y(top) - 5} textAnchor="middle">{top}</text>
          <text className="axis" x={pad.l} y={H - 5}>second 1</text>
          <text className="axis" x={pad.l + returns.length * step} y={H - 5} textAnchor="end">{returns.length > 4 ? returns.length : ""}</text>
        </svg>
        {at !== null && at < returns.length && <Tip left={((pad.l + (at + 0.5) * step) / W) * 100} value={`${returns[at]} back`} label={`second ${at + 1}`} />}
      </div>
    </figure>
  );
}

function column(x: number, top: number, width: number, base: number): string {
  const r = Math.min(4, width / 2, base - top);
  return `M${x},${base}V${top + r}Q${x},${top} ${x + r},${top}H${x + width - r}Q${x + width},${top} ${x + width},${top + r}V${base}Z`;
}

function Tip({ left, value, label }: { left: number; value: string; label: string }) {
  return <div className="tip" style={left > 60 ? { right: `${100 - left + 1.5}%` } : { left: `${left + 1.5}%` }}><b>{value}</b> <span>{label}</span></div>;
}
