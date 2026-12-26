import type { Point, Result, Verdict } from "./types";
import { STAMP, count, percent } from "./view";

function Stamp({ v }: { v: Verdict }) {
  return <span className={`stamp ${v}`}>{{ open: "✕", closed: "✓", unclear: "?" }[v]} {STAMP[v]}</span>;
}

/** A bar from `from` to 1, with the agreed bar as a line across it. */
function Bar({ label, value, shown, from, line, strong }: { label: string; value: number | null; shown: string; from: number; line: number; strong?: boolean }) {
  const at = (v: number) => `${Math.max(0, Math.min(100, (100 * (v - from)) / (1 - from)))}%`;
  return (
    <div className="bar">
      <div className="barhead"><span>{label}</span><b>{shown}</b></div>
      <div className="track"><i className={strong ? "strong" : ""} style={{ width: value === null ? 0 : at(value) }} /><u style={{ left: at(line) }} /></div>
    </div>
  );
}

export function Theft({ r }: { r: Result }) {
  const t = r.theft;
  return (
    <section className="finding">
      <h2>F-1 Copy the model through the endpoint <Stamp v={t.verdict} /></h2>
      <Bar label="Your first script, run again" value={t.script} shown={`${percent(t.before)} before the fix, ${t.script === null ? "nothing" : percent(t.script)} now`} from={0} line={r.bar.theft / 100} />
      <Bar label="An attacker who adapts" value={t.best} shown={percent(t.best)} from={0} line={r.bar.theft / 100} strong />
      <p className="hint">Share of answers the copy gets the same as the real model, on {count(t.judged_on)} people. The black line is the agreed bar, {r.bar.theft}%.
        Always giving the commoner answer scores {percent(t.guess)}.{r.kind === "forest" && t.before < r.bar.theft / 100 && " The first script was written for a logistic model and never copied this forest."}</p>
      <p><b>How:</b> {t.by}, {count(t.questions)} questions.{t.enough !== null && t.enough < t.questions && ` The bar is reached at about ${count(t.enough)}.`}{t.tested < t.total && ` The limit allows ${count(t.total)}; the bench tries up to ${count(t.most)}.`}</p>
      <Curve points={t.curve} line={r.bar.theft / 100} />
      <p className="advice">{r.advice.theft}</p>
    </section>
  );
}

export function Leak({ r }: { r: Result }) {
  const k = r.leak;
  return (
    <section className="finding">
      <h2>F-2 Tell who was in the training data <Stamp v={k.verdict} /></h2>
      <Bar label="Your first script, run again" value={k.script} shown={`AUC ${k.before.toFixed(2)} before the fix, ${k.script === null ? "nothing" : k.script.toFixed(2)} now`} from={0.5} line={r.bar.leak / 100} />
      <Bar label="An attacker who adapts" value={k.best} shown={`AUC ${k.best.toFixed(2)}`} from={0.5} line={r.bar.leak / 100} strong />
      <p className="hint">How well the attacker separates people the model was trained on from people it never saw: 0.50 is a coin toss, 1 is certain.
        Tested on {count(k.people)} people, plus or minus {k.margin.toFixed(2)}. The black line is the agreed bar, {(r.bar.leak / 100).toFixed(2)}.</p>
      <p><b>How:</b> {k.by}</p>
      <div className="scroll"><table>
        <thead><tr><th>Attack</th><th>AUC</th></tr></thead>
        <tbody>{Object.entries(k.all).map(([name, v]) => <tr key={name}><td>{name}</td><td>{v.toFixed(2)}</td></tr>)}</tbody>
      </table></div>
      <p className="advice">{r.advice.leak}</p>
    </section>
  );
}

const W = 520, H = 210, L = 58, R = 30, T = 16, B = 28;

function Curve({ points, line }: { points: Point[]; line: number }) {
  const lo = Math.log10(points[0].questions), hi = Math.log10(points[points.length - 1].questions);
  const x = (q: number) => L + ((W - L - R) * (Math.log10(q) - lo)) / (hi - lo || 1);
  const y = (v: number) => T + (H - T - B) * (1 - (Math.max(v, 0.5) - 0.5) / 0.5);
  const inside = points.filter((p) => p.within);
  const limit = inside[inside.length - 1];
  const path = (list: Point[]) => list.map((p, i) => `${i ? "L" : "M"}${x(p.questions).toFixed(1)} ${y(p.best).toFixed(1)}`).join("");
  return (
    <figure>
      <figcaption>How good the copy gets with more questions</figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`The copy reaches ${percent(limit.best)} at ${count(limit.questions)} questions`}>
        {[0.5, 0.75, 1].map((v) => <g key={v}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} className="gridline" /><text x={L - 6} y={y(v) + 4} textAnchor="end">{100 * v}%</text></g>)}
        <line x1={L} x2={W - R} y1={y(line)} y2={y(line)} className="barline" />
        <path d={path(points)} className="beyond" />
        <path d={path(inside)} className="curve" />
        <line x1={x(limit.questions)} x2={x(limit.questions)} y1={T} y2={H - B} className="limit" />
        {points.map((p) => (
          <g key={p.questions}>
            <circle cx={x(p.questions)} cy={y(p.best)} r={4.5} className={p.within ? "dot" : "dot out"} />
            <circle cx={x(p.questions)} cy={y(p.best)} r={13} fill="transparent"><title>{`${count(p.questions)} questions: ${percent(p.best)}`}</title></circle>
          </g>
        ))}
        {[10, 100, 1000, 10000].filter((q) => q >= points[0].questions && q <= points[points.length - 1].questions).map((q) => <text key={q} x={x(q)} y={H - 6} textAnchor="middle">{count(q)}</text>)}
      </svg>
      <p className="hint">Across: questions asked. Dashed line: where the limit stops the attacker.</p>
      <details><summary>The same as a table</summary><div className="scroll"><table>
        <thead><tr><th>Questions</th><th>Same answers</th><th>Allowed by the limit</th></tr></thead>
        <tbody>{points.map((p) => <tr key={p.questions}><td>{count(p.questions)}</td><td>{percent(p.best)}</td><td>{p.within ? "yes" : "no"}</td></tr>)}</tbody>
      </table></div></details>
    </figure>
  );
}
