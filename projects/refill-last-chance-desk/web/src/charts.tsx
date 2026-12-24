import { axisBottom, axisLeft, max, scaleBand, scaleLinear, scaleUtc, select, utcFormat, utcMonth } from "d3";
import { useEffect, useRef, useState } from "react";
import type { Call, Run, TimelineData } from "./types";
import { at, between, lanes, long, many, pct, plus, short, weeks } from "./view";

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [w, set] = useState(0);
  useEffect(() => {
    const o = new ResizeObserver(([e]) => set(Math.floor(e.contentRect.width)));
    o.observe(ref.current!);
    return () => o.disconnect();
  }, []);
  return [ref, w] as const;
}

export function Timeline({ data }: { data: TimelineData }) {
  const [box, width] = useWidth();
  const axis = useRef<SVGGElement>(null);
  const [tip, setTip] = useState("");
  const longest = data.projection.length - 1;
  const best = data.last_refill ? between(data.today, data.last_refill) : 0;
  const [refill, setRefill] = useState(best);
  const ours = data.views[0];
  const first = data.views.reduce((a, v) => (v.first < a ? v.first : a), ours.first);
  const bottles = lanes(ours.fills);
  const LANE = 13, TOP = 30, BAND = 26;
  const bandTop = TOP + 18 + (Math.max(0, ...bottles.map((b) => b.lane)) + 1) * LANE + 26;
  const step = BAND + 26;
  const bottom = bandTop + data.views.length * step;
  const x = scaleUtc([at(first), at(plus(data.end, 1))], [0, Math.max(width, 10)]);
  const X = (iso: string) => x(at(iso));
  const W = (a: string, b: string) => Math.max(1, X(plus(b, 1)) - X(a));
  const cut = (r: Run) => (r.to < data.today || r.from >= data.today ? [r] : [{ from: r.from, to: plus(data.today, -1) }, { from: data.today, to: r.to }]);
  const clip = (iso: string) => (iso > data.end ? data.end : iso);

  useEffect(() => {
    if (!width || !axis.current) return;
    const narrow = width < 560;
    select(axis.current)
      .call(axisBottom<Date>(x).tickValues(x.ticks(utcMonth.every(narrow ? 2 : 1)!).filter((d) => x(d) < width - 12)).tickFormat((d) => utcFormat("%b")(d)).tickSizeOuter(0));
  });

  const when = plus(data.today, refill);
  const result = data.projection[refill];
  const canMove = data.projection.length > 0 && data.last_refill !== null;
  const hover = (text: string) => ({ onMouseEnter: () => setTip(text), onMouseLeave: () => setTip(""), onClick: () => setTip(text) });
  const anchor = (iso: string) => (X(iso) > width - 130 ? "end" : "start");

  // Near the right edge the last safe day is written to the left, so "today" moves one line down.
  const below = data.last_refill !== null && anchor(data.last_refill) === "end";

  return (
    <div className="chart" ref={box}>
      {canMove && (
        <div className="slider">
          <label htmlFor="refill">Next refill on <b>{long(when)}</b></label>
          <input id="refill" type="range" min={0} max={longest} value={refill} onChange={(e) => setRefill(Number(e.target.value))}
            aria-valuetext={`${long(when)}, ${pct(result)}`} />
          <output className={result >= data.goal ? "good" : "bad"}>
            {result >= data.goal ? "✓" : "✕"} {pct(result)} at the end of the year if no day is missed after that. {result >= data.goal ? "Passes." : `Under ${data.goal}%, fails.`}
          </output>
        </div>
      )}
      {width > 0 && (
        <svg width={width} height={bottom + 24} role="img"
          aria-label={`${data.member}, ${data.name}: ${pct(ours.pdc)} of days covered so far, ${many(ours.gaps.length, "gap")}`}>
          <defs>
            <pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <rect width="6" height="6" fill="#e4e7ea" /><rect width="2" height="6" fill="#9aa3ab" />
            </pattern>
          </defs>
          <text x={0} y={TOP + 10} className="rowname">Bottles picked up</text>
          {bottles.map((b) => (
            <rect key={b.rx + b.day} x={X(b.day)} y={TOP + 18 + b.lane * LANE} width={Math.max(2, W(b.day, clip(b.until)) - 2)} height={8} rx={4} className="bottle"
              {...hover(`${b.drug}, ${b.supply} days, picked up ${long(b.day)}, really used ${short(b.from)} to ${short(b.to)}`)} />
          ))}
          {data.views.map((v, i) => {
            const y = bandTop + i * step;
            return (
              <g key={v.name}>
                <text x={0} y={y - 7} className="rowname">{v.name}: {pct(v.pdc)} so far</text>
                <rect x={0} y={y} width={width} height={BAND} className="empty" />
                {v.covered.flatMap(cut).map((r) => <rect key={r.from} x={X(r.from)} y={y} width={W(r.from, r.to)} height={BAND}
                  className={r.from >= data.today ? "onhand" : "covered"} {...hover(`${r.from >= data.today ? "Medicine in hand" : "Covered"} ${short(r.from)} to ${short(r.to)}, ${many(between(r.from, r.to) + 1, "day")}`)} />)}
                {v.gaps.map((r) => <rect key={r.from} x={X(r.from)} y={y} width={W(r.from, r.to)} height={BAND} className="gap"
                  {...hover(`No medicine ${short(r.from)} to ${short(r.to)}, ${many(between(r.from, r.to) + 1, "day")}`)} />)}
                {v.hospital.map((r) => <rect key={r.from} x={X(r.from)} y={y} width={W(r.from, r.to)} height={BAND} fill="url(#hatch)"
                  {...hover(`In hospital ${short(r.from)} to ${short(r.to)}, ${many(between(r.from, r.to) + 1, "day")} left out of the count`)} />)}
                {i === 0 && canMove && <rect x={X(when)} y={y + 1} width={W(when, data.end)} height={BAND - 2} className="after" />}
              </g>
            );
          })}
          <line x1={X(data.today)} x2={X(data.today)} y1={below ? 30 : 14} y2={bottom - 24} className="today" />
          <text x={X(data.today) + (X(data.today) < 45 ? 5 : -5)} y={below ? 27 : 12} textAnchor={X(data.today) < 45 ? "start" : "end"} className="mark">today</text>
          {data.last_refill && <>
            <line x1={X(data.last_refill)} x2={X(data.last_refill)} y1={16} y2={bottom - 24} className="last" />
            <text x={X(data.last_refill)} y={12}
              textAnchor={anchor(data.last_refill)} className="mark strong">last safe {short(data.last_refill)}</text>
          </>}
          <g ref={axis} transform={`translate(0,${bottom - 18})`} className="axis" />
        </svg>
      )}
      <p className="tip" aria-live="polite">{tip || "Point at or tap a bar to read its dates."}</p>
      <ul className="legend">
        <li><i className="k covered" />covered</li><li><i className="k gap" />no medicine</li><li><i className="k onhand" />in hand from today</li>
        {data.views.some((v) => v.hospital.length) && <li><i className="k hatch" />in hospital, not counted</li>}
        {canMove && <li><i className="k after" />if refilled on the chosen day</li>}
      </ul>
      {data.reversed.length > 0 && <p className="note">Reversed claims, not counted: {data.reversed.map((f) => `${f.drug} of ${short(f.day)}`).join(", ")}.</p>}
    </div>
  );
}

export function WeekChart({ calls, today, perWeek }: { calls: Call[]; today: string; perWeek: number }) {
  const [box, width] = useWidth();
  const xAxis = useRef<SVGGElement>(null), yAxis = useRef<SVGGElement>(null);
  const [tip, setTip] = useState("");
  const data = weeks(calls, today);
  const H = 170, L = 26, B = 24;
  const x = scaleBand(data.map((d) => d.start), [L, Math.max(width, L + 10)]).paddingInner(0.12);
  const y = scaleLinear([0, Math.max(5, max(data, (d) => d.count) ?? 0)], [H - B, 18]).nice();
  useEffect(() => {
    if (!width || !xAxis.current || !yAxis.current) return;
    const every = Math.ceil(data.length / (width / 62));
    select(xAxis.current).call(axisBottom(x).tickValues(data.filter((_, i) => i % every === 0).map((d) => d.start)).tickFormat(short).tickSize(0).tickPadding(7));
    select(yAxis.current).call(axisLeft(y).ticks(4).tickSize(0).tickPadding(6));
  });
  if (!data.length) return <div ref={box}><p className="note">No open deadline is left this year.</p></div>;
  return (
    <div className="chart" ref={box}>
      {width > 0 && (
        <svg width={width} height={H} role="img" aria-label={`Last safe refill days per week: ${data.map((d) => `${short(d.start)}: ${d.count}`).join(", ")}`}>
          {y.ticks(4).slice(1).map((t) => <line key={t} x1={L} x2={width} y1={y(t)} y2={y(t)} className="grid" />)}
          {data.map((d) => {
            const top = y(d.count), w = Math.min(x.bandwidth(), 46), left = x(d.start)! + (x.bandwidth() - w) / 2;
            return (
              <g key={d.start} onMouseEnter={() => setTip(`Week of ${long(d.start)}: ${many(d.count, "last chance ends", "last chances end")}`)} onMouseLeave={() => setTip("")}>
                <rect x={x(d.start)} y={0} width={x.bandwidth()} height={H - B} fill="transparent" />
                {d.count > 0 && <path d={`M${left},${H - B}V${top + 4}q0,-4 4,-4h${w - 8}q4,0 4,4V${H - B}z`} className="covered" />}
                {d.count > 0 && <text x={left + w / 2} y={top - 5} textAnchor="middle" className="mark">{d.count}</text>}
              </g>
            );
          })}
          <g ref={xAxis} transform={`translate(0,${H - B})`} className="axis" />
          <g ref={yAxis} transform={`translate(${L},0)`} className="axis" />
        </svg>
      )}
      <p className="tip">{tip || `Week by week, starting Monday. You can make ${perWeek} calls a week.`}</p>
    </div>
  );
}
