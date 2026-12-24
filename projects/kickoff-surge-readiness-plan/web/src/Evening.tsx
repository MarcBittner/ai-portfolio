import { useLayoutEffect, useRef, useState } from "react";
import type { Check, Scenario, Service } from "./types";
import { clock, hourTicks, line, mins, runs, top } from "./view";

const H = 58;
export const STATUS = {
  holds: { icon: "✓", text: "Holds" },
  spends: { icon: "!", text: "Spends budget" },
  breaks: { icon: "✕", text: "Breaks its SLO" },
};

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(600);
  useLayoutEffect(() => {
    const el = ref.current!;
    const seen = new ResizeObserver(() => setW(Math.max(200, el.clientWidth)));
    seen.observe(el);
    setW(Math.max(200, el.clientWidth));
    return () => seen.disconnect();
  }, []);
  return [ref, w] as const;
}

function Strip({ s, check, w, at, onHover }: { s: Service; check: Check; w: number; at: number | null; onHover: (i: number | null) => void }) {
  const n = s.timeline.ready.length;
  const max = top(s);
  const x = (i: number) => (i / (n - 1)) * w;
  const y = (v: number) => H - (v / max) * (H - 4);
  const { needed, ready, short } = s.timeline;
  const move = (e: React.PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    onHover(Math.min(n - 1, Math.max(0, Math.round(((e.clientX - box.left) / box.width) * (n - 1)))));
  };
  return (
    <div className="strip">
      <svg width={w} height={H} role="img" onPointerMove={move} onPointerLeave={() => onHover(null)}
        aria-label={`${s.name}: ${mins(s.bad)} failing minutes${s.first ? `, from ${s.first}` : ""}`}>
        {check.waves.map((v, i) => <line key={i} className="kick" x1={x(v.at - check.start)} x2={x(v.at - check.start)} y1={0} y2={H} />)}
        <path className="ready-fill" d={`${line(ready, x, y)}L${w} ${H}L0 ${H}Z`} />
        {runs(short).map(([a, b]) => {
          const end = Math.min(n - 1, b + 1);
          const back = ready.slice(a, end + 1).map((v, i) => `L${x(a + i).toFixed(1)} ${y(v).toFixed(1)}`).reverse().join("");
          return <g key={a}>
            <path className="short" d={`${line(needed.slice(a, end + 1), (i) => x(a + i), y)}${back}Z`} />
            <rect className="short" x={x(a)} width={Math.max(2, x(end) - x(a))} y={H - 4} height={4} />
          </g>;
        })}
        <path className="ready" d={line(ready, x, y)} />
        {s.unit && <path className="needed" d={line(needed, x, y)} />}
        <line className="base" x1={0} x2={w} y1={H - 0.5} y2={H - 0.5} />
        {at !== null && <line className="cross" x1={x(at)} x2={x(at)} y1={0} y2={H} />}
      </svg>
      {at !== null && (
        <span className="tip" style={x(at) > w / 2 ? { right: w - x(at) + 6 } : { left: x(at) + 6 }}>
          {clock(check.start + at)}: {ready[at]} ready{s.unit && `, ${needed[at]} needed`}{short[at] && ", people turned away"}
        </span>
      )}
    </div>
  );
}

export function Evening({ check, scenario }: { check: Check; scenario: Scenario }) {
  const [ref, w] = useWidth();
  const [at, setAt] = useState<number | null>(null);
  const n = scenario.services[0].timeline.ready.length;
  const x = (minute: number) => ((minute - check.start) / (n - 1)) * w;
  return (
    <div className="evening">
      <div className="row head">
        <div className="who legend">
          <span><i className="k-needed" />Pods needed</span>
          <span><i className="k-ready" />Pods ready</span>
          <span><i className="k-short" />Turned away</span>
        </div>
        <div className="plot axis" ref={ref}>
          {hourTicks(check.start, n - 20, w < 420 ? 120 : 60).map((m) => <span key={m} style={{ left: x(m) }}>{clock(m).replace(":00", "")}</span>)}
        </div>
      </div>
      {scenario.services.map((s) => (
        <div className="row" key={s.name}>
          <div className="who">
            <b>{s.name}</b>
            {s.paused ? <span className="state">Paused</span> : s.unit
              ? <span className={`state ${s.status}`}><i>{STATUS[s.status].icon}</i>{STATUS[s.status].text}</span>
              : <span className="state">Batch work</span>}
            {s.unit && <small>{s.bad ? `${mins(s.bad)} failing min, ${mins(s.left)} left` : `${mins(s.left)} budget min left`}</small>}
          </div>
          <div className="plot">
            <Strip s={s} check={check} w={w} at={at} onHover={setAt} />
            {s.bad >= 1 && <p className="reason">
              {s.reasons.filter((r, i) => !i || r.minutes >= 2).map((r) => <span key={r.cause}><b>{mins(r.minutes)} min:</b> {r.text} </span>)}
              {s.turned_away > 0 && `${s.turned_away.toLocaleString("en-US")} ${s.unit.replace(" a minute", "")} do not go through on the first try.`}</p>}
          </div>
        </div>
      ))}
      <p className="note">Thin vertical lines are kickoffs: {check.waves.map((v) => `${v.games.toLocaleString("en-US")} games at ${v.time}`).join(", ")}. Times are {check.time_zone.replace("_", " ")}. A minute fails when under 99% of its demand is served.</p>
    </div>
  );
}
