import type { Case, Settings, Side } from "./types";
import { caseLine, CAUSES, clock, early, money, position, signed, stamp } from "./view";

function Half({ c, side, which, sameBar, settings }: { c: Case; side: Side; which: "nb" | "pt"; sameBar: boolean; settings: Settings }) {
  const [from, to] = sameBar ? [c.before, c.close] : [c.close, c.next];
  const move = from && to ? (to / from - 1) * 100 : null;
  return (
    <div className={`half ${which}`}>
      <h4>{which === "nb" ? "The notebook" : "The live port"} <span className={`pos p${side.position}`}>{position(side.position)}</span></h4>
      {side.seen.length === 0 && <p className="soft">No headline in the last 60 minutes.</p>}
      <ul className="seen">
        {side.seen.map((s) => {
          const late = early(s, c.time);
          return (
            <li key={s.story} className={late ? "late" : ""}>
              <strong>{s.text}</strong>
              <small>
                {s.revision > 0 ? "Edit, published" : "Published"} {clock(s.published)}, received {clock(s.received)}. Score {s.score.toFixed(2)}
              </small>
              <span className="words">
                {s.words.filter((w) => Math.abs(w.weight) >= 0.2).map((w, i) => (
                  <span key={i}>{w.text} {w.weight > 0 ? "+" : "−"}{Math.abs(w.weight).toFixed(2)}</span>
                ))}
              </span>
              {late && <em>{late}</em>}
            </li>
          );
        })}
      </ul>
      <dl>
        <div><dt>Sum of scores</dt><dd>{side.raw.toFixed(2)}</dd></div>
        <div><dt>Usual level and spread</dt><dd>{side.mean.toFixed(3)} and {side.std.toFixed(3)}</dd></div>
        <div><dt>Scaled score (enters beyond ±{settings.threshold})</dt><dd>{side.z.toFixed(2)}</dd></div>
        <div><dt>Price move{move === null ? "" : `, ${sameBar ? "bar before" : "bar after"} the decision`}</dt><dd>{move === null ? "none" : `${move >= 0 ? "+" : "−"}${Math.abs(move).toFixed(2)}%`}</dd></div>
        <div><dt>Result after costs</dt><dd>{signed(side.pnl)}</dd></div>
      </dl>
    </div>
  );
}

type Props = {
  c: Case; cause: number; index: number; of: number; settings: Settings; sameBarOpen: boolean;
  onStep: (by: number) => void; onClose: () => void;
};

export function CaseView({ c, cause, index, of, settings, sameBarOpen, onStep, onClose }: Props) {
  const k = CAUSES[cause];
  return (
    <section className="case" aria-label="One decision, both sides">
      <div className="head">
        <h3>{c.symbol} at {stamp(c.time)}: {k.name.toLowerCase()}</h3>
        <div className="row">
          <button onClick={() => onStep(-1)} disabled={index === 0}>Previous case</button>
          <span className="soft">{index + 1} of {of}</span>
          <button onClick={() => onStep(1)} disabled={index + 1 >= of}>Next case</button>
          <button className="quiet" onClick={onClose}>Close</button>
        </div>
      </div>
      <p>{caseLine(c, cause)} The two results are {money(Math.abs(c.notebook.pnl - c.port.pnl))} apart. {k.why}</p>
      <div className="halves">
        <Half c={c} side={c.notebook} which="nb" sameBar={sameBarOpen} settings={settings} />
        <Half c={c} side={c.port} which="pt" sameBar={false} settings={settings} />
      </div>
      <div className="code">
        <div><small>Now: {k.before.file}, line {k.before.line}</small><pre>{k.before.text}</pre></div>
        <div><small>Corrected: {k.after.file}, line {k.after.line}</small><pre>{k.after.text}</pre></div>
      </div>
    </section>
  );
}
