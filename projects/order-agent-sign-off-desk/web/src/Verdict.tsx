import type { Line, Replay } from "./types";
import { idle, num, some, steps, toggled, usd } from "./view";

type Props = { r: Replay; setLine: (change: (l: Line) => Line) => void; go: (period: string) => void; toMemo: () => void };

export function Verdict({ r, setLine, go, toMemo }: Props) {
  const { verdict: v, counts: c, money: m, repair, trimmed, next } = r;
  const tone = { stop: "bad", "not-worth": "warn", nothing: "warn", untested: "warn", used: "warn", confirm: "good", go: "good" }[v.kind];
  const act = { drop: () => setLine(() => ({ on: trimmed!.on, limit: trimmed!.limit })), add: () => setLine((l) => (l.on.includes(repair!.id) ? l : toggled(l, repair!.id))),
    next: () => go(next!.id), memo: toMemo };

  return (
    <section className={`verdict ${tone}`} aria-label="Verdict">
      <div className="months" role="group" aria-label="Orders to replay">
        {r.periods.slice(0, 12).map((p, i) => (
          <button key={p.id} aria-pressed={p.id === r.period} onClick={() => go(p.id)}>
            <b>{p.label}</b>
            <span>{some(p.cases, r.own ? "case" : "order")}, {i === 0 ? "the line is set on these" : !p.opened ? "not opened yet" : p.proof ? "a fair test" : "opened, no proof"}</span>
          </button>
        ))}
      </div>
      <div className="says" aria-live="polite">
        <h2>{v.title}</h2>
        <p>{v.text}</p>
        {v.kind === "stop" && (repair
          ? <p>The check "{repair.name}" is off. It would have stopped {repair.catches} of them
            {repair.needless ? <>, and {repair.needless} right {repair.needless === 1 ? "one" : "ones"} with them.</> : <>, and no right ones.</>}</p>
          : <p>No check in the list stops these. They need a new check, or that kind of work stays with people.</p>)}
        {steps(r)[0]?.[0] === "drop" && <p>{idle(trimmed!.dropped)}</p>}
        <div className="row">{steps(r).map(([does, label], i) => <button key={label} className={i ? "quiet" : "main"} onClick={act[does]}>{label}</button>)}</div>
      </div>
      <dl>
        <div><dt>{r.own ? "Finished" : "Booked"} alone</dt><dd>{num(c.alone)} <small>of {num(c.cases)}</small></dd></div>
        <div className={c.wrong ? "alarm" : ""}><dt>Wrong among them</dt><dd>{num(c.wrong)} {c.wrong > 0 && <small>{usd(c.wrong_value)}</small>}</dd></div>
        <div><dt>Hours saved a quarter</dt><dd>{num(m.net_hours)} <small>of {num(m.baseline_hours)}</small></dd></div>
        <div className={m.first_year < 0 ? "alarm" : ""}><dt>First year, less the build</dt><dd>{usd(m.first_year)}</dd></div>
      </dl>
      <p className="sum">
        {c.stopped_wrong > 0 && <>The checks stopped {some(c.stopped_wrong, r.own ? "wrong case" : "wrong booking")}. </>}
        A person still handles {num(c.stopped)}, counted at full time.{c.alone > 0 && <> The largest {r.own ? "case finished" : "order booked"} alone is worth {usd(c.largest)}.</>}
      </p>
    </section>
  );
}
