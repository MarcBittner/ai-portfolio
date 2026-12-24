import type { Assessment, Option } from "./types";
import { CAUSE, inOrder, pct, points, pts, said, scale, STATUS } from "./view";

export function Fair({ a }: { a: Assessment }) {
  const c = a.options.find((o) => o.key === "course")!;
  if (c.raw_yes === null || c.raw_no === null) return null;
  const same = c.held_equal.join(", ");
  const Pair = ({ yes, no }: { yes: number; no: number }) => (
    <div className="pair">
      {[["Took it", yes, "took"], ["Did not", no, "not"]].map(([name, v, cls]) => (
        <div key={name as string} title={`${name}: ${pct(v as number)}`}><span>{name}</span><i className={cls as string} style={{ width: `${(v as number) * 0.62}%` }} /><b>{pct(v as number)}</b></div>))}
    </div>);
  const raw = c.raw_yes - c.raw_no;
  return (
    <div className="panel">
      <h2>Did the last course work?</h2>
      <div className="split">
        <div><h3>As the sponsor sees it</h3><Pair yes={c.raw_yes} no={c.raw_no} /><p>{points(raw)} {raw >= 0 ? "better" : "worse"} with the course.</p></div>
        {c.like_yes !== null && c.like_no !== null
          ? <div><h3>Like for like</h3><Pair yes={c.like_yes} no={c.like_no} />
            <p>{points(c.diff!)} {c.diff! >= 0 ? "better" : "worse"}{same ? <>, once people are compared only with others who match on: <b>{same}</b>.</> : ". The table holds nothing else to match people on."}</p></div>
          : <div><h3>Like for like</h3><p><b>Not possible.</b> {c.why}</p></div>}
      </div>
    </div>
  );
}

function Range({ o, s, gap }: { o: Option; s: ReturnType<typeof scale>; gap: number }) {
  const known = o.like_yes !== null || o.high > 0;
  const text = `${o.label}: closes ${pts(o.closes)} points, likely ${pts(o.low)} to ${pts(o.high)}, of a gap of ${pts(gap)}`;
  return (
    <div className="range" title={known ? text : "No range: there is nothing to compare"} aria-label={known ? text : "No range"} role="img">
      <i className="zero" style={{ left: `${s.at(0)}%` }} />
      {gap > 0 && <i className="gap" style={{ left: `${s.at(gap)}%` }} />}
      {known && <><i className="bar" style={{ left: `${s.at(o.low)}%`, width: `${s.at(o.high) - s.at(o.low)}%` }} />
        <i className="dot" style={{ left: `${s.at(o.closes)}%` }} /></>}
    </div>
  );
}

export function Causes({ a }: { a: Assessment }) {
  const s = scale(a);
  return (
    <div className="panel">
      <h2>What would close the gap?</h2>
      <p className="key">{a.gap > 0 ? <>The gap is <b>{pts(a.gap)} points</b>. Dot: points closed if everyone had it. Bar: likely range. Dashed line: the whole gap.</>
        : <>There is no gap. Dot: points gained if everyone had it. Bar: likely range.</>}</p>
      <ul className="causes">
        {inOrder(a.options).map((o) => (
          <li key={o.key} className={o.status}>
            <div className="name"><b>{CAUSE[o.key]}</b><small>{o.label}</small></div>
            <Range o={o} s={s} gap={a.gap} />
            <div className="state"><b>{STATUS[o.status].mark} {a.gap <= 0 && o.status === "shown" ? "Helps" : o.key === "skill" && o.status === "shown" ? "Skill gap found" : STATUS[o.status].tag}</b>
              {(o.like_yes !== null || o.high > 0) && <small>{o.closes < 0 ? "-" : ""}{points(o.closes)}</small>}</div>
            <p>{o.why}{said(o) && <span className="muted"> {said(o)}.</span>}</p>
          </li>))}
      </ul>
    </div>
  );
}
