import { useState } from "react";
import type { Design, Run, Work } from "./api";
import { DESIGN, FAILURE, STATE, num } from "./words";

const DESIGNS = Object.keys(DESIGN) as Design[];

export function Drill({ work, runs, module, onDesign }: {
  work: Work; runs: Record<Design, Run[]>; module: string; onDesign: (d: Design) => void;
}) {
  const [picked, setPicked] = useState<{ design: Design; failure: string } | null>(null);
  const failures = runs.call.map((r) => r.failure);
  const design = picked?.design ?? work.design;
  const worst = runs[design].find((r) => !STATE[r.state].ok) ?? runs[design].find((r) => r.failure === "reply_lost")!;
  const run = picked ? runs[picked.design].find((r) => r.failure === picked.failure)! : worst;
  const here = work.caller_moves ? module : "the rest";
  const there = work.caller_moves ? "the rest" : module;

  return (
    <div className="drill">
      <h4>The transaction today</h4>
      <p className="hint">Orange lines touch {module}, blue lines touch the rest.</p>
      <ol className="sql">
        {work.lines.map((l, i) => (
          <li key={i} className={l.moves ? "moves" : ""}><span className="side">{l.moves ? module : "the rest"}</span><code>{l.sql}</code></li>
        ))}
      </ol>
      <p className="hint">
        {work.decision && "It locks a row on the other side before it decides. After the cut, that lock is gone. "}
        {work.remote.length > 0 && (work.repeatable
          ? "The write on the other side sets fixed values, so sending it twice does no harm."
          : "The write on the other side adds a row or a value, so sending it twice is not the same as once.")}
      </p>
      <h4>What happens after the cut, when something fails</h4>
      <p className="hint">Four ways to split it. Click a result to read its steps.</p>
      <div className="scroll">
        <table className="matrix">
          <thead><tr><th scope="col">Failure</th>
            {DESIGNS.map((d) => (
              <th scope="col" key={d} className={d === work.design ? "chosen" : ""}>
                {DESIGN[d]}
                <button type="button" disabled={d === work.design} onClick={() => { setPicked(null); onDesign(d); }}>
                  {d === work.design ? "In the plan" : "Use this"}
                </button>
              </th>
            ))}</tr></thead>
          <tbody>
            {failures.map((f) => (
              <tr key={f}><th scope="row">{FAILURE[f]}</th>
                {DESIGNS.map((d) => {
                  const r = runs[d].find((x) => x.failure === f)!;
                  const s = STATE[r.state];
                  return (
                    <td key={d} className={d === work.design ? "chosen" : ""}>
                      <button type="button" className={`cell ${s.ok ? "ok" : "no"}`} aria-pressed={run === r}
                        onClick={() => setPicked({ design: d, failure: f })}>{s.ok ? "✓" : "✕"} {s.text}</button>
                    </td>
                  );
                })}</tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className={`trace ${STATE[run.state].ok ? "ok" : "no"}`}>
        <h5>{DESIGN[design]}: {FAILURE[run.failure].toLowerCase()}</h5>
        <ol>{run.steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
        <p>
          <strong>{STATE[run.state].text}.</strong>{" "}
          {work.local.map((t, i) => <span key={t} className="count">{t} ({here}) {run.local[i]}×</span>)}
          {work.remote.map((t, i) => <span key={t} className={`count ${run.remote[i] > 1 ? "hot" : ""}`}>{t} ({there}) {run.remote[i]}×</span>)}
        </p>
      </div>
      {!work.safe && (
        <p className="alert">The plan uses “{DESIGN[work.design]}”. It costs {num(work.weeks)} engineer-weeks and fails in the red cases.{" "}
          <button type="button" onClick={() => { setPicked(null); onDesign(work.best_design); }}>Go back to “{DESIGN[work.best_design]}”</button></p>
      )}
    </div>
  );
}
