import { useState } from "react";
import type { Line, Week } from "./api";
import { percent, shortDay, times, whole } from "./text";

const W = 640, H = 220, LEFT = 34, BOTTOM = 26, TOP = 12;

/** Per week: outcomes seen, the ones that by past filing speed are still to come, and what the model predicted. */
export function Weeks({ weeks, outcomes, cases }: { weeks: Week[]; outcomes: string; cases: string }) {
  const [at, setAt] = useState<number | null>(null);
  if (!weeks.length) return null;
  const top = Math.max(...weeks.map((w) => Math.max(w.predicted, w.estimate ?? 0, w.seen))) * 1.08 || 1;
  const step = (W - LEFT) / weeks.length;
  const y = (v: number) => TOP + (H - TOP - BOTTOM) * (1 - v / top);
  const grid = [0, 0.5, 1].map((g) => Math.round((top * g) / 1.08));
  const first = weeks.findIndex((w) => w.review);
  const shown = at === null ? null : weeks[at];
  return (
    <figure>
      <figcaption>
        <b>{outcomes[0].toUpperCase() + outcomes.slice(1)} by week of the {cases}</b>
        <span className="key"><i className="seen" />Seen by today</span>
        <span className="key"><i className="coming" />Probably still to come</span>
        <span className="key"><i className="mark" />Predicted by the model</span>
      </figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${outcomes} per week: seen, still to come and predicted`} onMouseLeave={() => setAt(null)}>
        {first >= 0 && <rect className="period" x={LEFT + first * step} y={0} width={(weeks.length - first) * step} height={H - BOTTOM} />}
        {first >= 0 && <text x={LEFT + first * step + 5} y={TOP} className="small">Under review</text>}
        {grid.map((g) => <g key={g}><line className="grid" x1={LEFT} x2={W} y1={y(g)} y2={y(g)} /><text className="small" x={LEFT - 6} y={y(g) + 4} textAnchor="end">{g}</text></g>)}
        {weeks.map((w, i) => {
          const x = LEFT + i * step + step * 0.2, width = step * 0.6;
          const est = w.estimate ?? w.seen;
          return (
            <g key={w.end} onMouseEnter={() => setAt(i)} onClick={() => setAt(i)} className={at === i ? "on" : ""}>
              <rect x={LEFT + i * step} y={0} width={step} height={H - BOTTOM} fill="transparent" />
              {est > w.seen && <rect className="coming" x={x} width={width} y={y(est)} height={Math.max(0, y(w.seen) - y(est) - 2)} rx={3} />}
              <rect className="seen" x={x} width={width} y={y(w.seen)} height={H - BOTTOM - y(w.seen)} rx={2} />
              <line className="mark" x1={x - 3} x2={x + width + 3} y1={y(w.predicted)} y2={y(w.predicted)} />
              {i % 3 === (weeks.length - 1) % 3 && <text className="small" x={x + width / 2} y={H - 8} textAnchor={i === weeks.length - 1 ? "end" : "middle"}>{shortDay(w.end)}</text>}
            </g>
          );
        })}
      </svg>
      <p className="hint" aria-live="polite">
        {shown
          ? `Week to ${shortDay(shown.end)}: ${shown.cases} ${cases}, ${whole(shown.predicted)} ${outcomes} predicted, ${shown.seen} seen. ${percent(shown.filed_part)} should be in by today${shown.estimate === null ? ", too early to estimate the rest." : `, so about ${whole(shown.estimate)} in the end.`}`
          : "Point at or tap a week for its numbers. A week with less than 15% of its outcomes due gets no estimate."}
      </p>
    </figure>
  );
}

const MAX = 4;
const place = (r: number) => 100 * Math.min(1, Math.max(0, (Math.log(r) + Math.log(MAX)) / (2 * Math.log(MAX))));

/** Seen over expected-by-today on a log scale, with the reader's limit as the grey zone. */
export function Interval({ low, high, ratio, tolerance }: { low: number; high: number; ratio: number; tolerance: number }) {
  const limit = 1 + tolerance;
  const out = ratio > limit || ratio < 1 / limit;
  return (
    <div className="interval" role="img" aria-label={`${times(ratio)}, between ${times(low)} and ${times(high)}`}>
      <i className="zone" style={{ left: `${place(1 / limit)}%`, width: `${place(limit) - place(1 / limit)}%` }} />
      <i className="one" style={{ left: `${place(1)}%` }} />
      <i className="bar" style={{ left: `${place(low)}%`, width: `${place(high) - place(low)}%` }} />
      <i className={out ? "dot out" : "dot"} style={{ left: `${place(ratio)}%` }} />
    </div>
  );
}

export function Groups({ rows, tolerance, segmentBy }: { rows: Line[]; tolerance: number; segmentBy: string }) {
  const body = (kind: Line["kind"], title: string) => (
    <>
      <tr className="sub"><th colSpan={5}>{title}</th></tr>
      {rows.filter((g) => g.kind === kind).map((g) => (
        <tr key={kind + g.name}>
          <td>{g.name}</td><td className="n">{whole(g.expected_now)}</td><td className="n">{g.seen}</td>
          <td className="n"><b>{times(g.ratio)}</b></td>
          <td className="wide">{g.ratio !== null && <Interval low={g.low} high={g.high} ratio={g.ratio} tolerance={tolerance} />}</td>
        </tr>
      ))}
    </>
  );
  return (
    <div className="scroll">
      <table className="groups">
        <thead><tr><th>Group</th><th className="n">Due by today</th><th className="n">Seen</th><th className="n">Seen ÷ due</th>
          <th className="wide"><div className="scale"><i>0.25×</i><i>fits at 1×</i><i>4×</i></div></th></tr></thead>
        <tbody>{body("segment", `By ${segmentBy}`)}{body("band", "By score")}</tbody>
      </table>
    </div>
  );
}
