import { useEffect, useState } from "react";
import type { Act } from "./App";
import type { Score, State } from "./api";

export function TestTab({ s, act, busy }: { s: State; act: Act; busy: string }) {
  const [right, setRight] = useState(s.rules.min_right);
  const [cases, setCases] = useState(String(s.rules.min_cases));
  useEffect(() => { setRight(s.rules.min_right); setCases(String(s.rules.min_cases)); }, [s.rules.min_right, s.rules.min_cases]);
  const send = (r: number, c: string) => {
    const k = Number(c);
    if (!Number.isInteger(k) || k < 1 || k > 50) return setCases(String(s.rules.min_cases));
    if (r !== s.rules.min_right || k !== s.rules.min_cases) void act("rules", "/api/rules", { call_id: s.call.id, min_right: r, min_cases: k });
  };
  return (
    <>
      <section>
        <h2>Which changes has the agent earned the right to save alone?</h2>
        <p>
          Each reader is run on {s.scores.rules.calls} past calls whose right answer is known. A kind of change is saved alone only
          when it passes this rule. Your own decisions count as new cases.
        </p>
        <div className="bar rule">
          <label>Right in at least <b>{right}%</b>
            <input type="range" min={50} max={100} step={5} value={right} aria-label="Right in at least, percent"
              onChange={(e) => setRight(Number(e.target.value))} onPointerUp={() => send(right, cases)} onKeyUp={() => send(right, cases)} onBlur={() => send(right, cases)} />
          </label>
          <label>of at least <input type="number" min={1} max={50} value={cases} aria-label="Clear cases needed"
            onChange={(e) => setCases(e.target.value)} onBlur={() => send(right, cases)} onKeyDown={(e) => e.key === "Enter" && send(right, cases)} /> clear cases</label>
        </div>
      </section>
      <Table title="Plain rules" score={s.scores.rules} />
      {s.scores.model ? <Table title={`Language model: ${s.scores.model.name}, tested ${s.scores.model.at}`} score={s.scores.model} /> : (
        <section><h2>Language model</h2>
          <p>{s.model ? "Not tested yet, so its changes wait for a person." : "No language model is connected here. The agent reads with plain rules."}</p></section>
      )}
      {s.model && (
        <button className="main" disabled={!!busy} onClick={() => void act("test", `/api/test-model?call=${s.call.id}`, {})}>
          {busy === "test" ? "Reading the past calls…" : "Test the model on past calls"}
        </button>
      )}
    </>
  );
}

function Table({ title, score }: { title: string; score: Score }) {
  const wrong = score.cases.filter((c) => !c.right && !c.held);
  const held = score.cases.filter((c) => c.held);
  return (
    <section>
      <h2>{title}</h2>
      <div className="scroll">
        <table className="score">
          <thead><tr><th>Change</th><th>Saved alone?</th><th>Clear and right</th><th>Clear but wrong</th><th>Held by the checks</th><th>Missed</th><th>Worst case</th></tr></thead>
          <tbody>
            {score.fields.map((f) => (
              <tr key={f.field}>
                <td>{f.label}</td>
                <td><b className={f.alone ? "yes" : "no"}>{f.alone ? "Yes" : "No"}</b><small>{f.why}</small></td>
                <td>{f.right}{f.added ? <small>{f.added} of the clear cases are yours</small> : null}</td><td>{f.wrong}</td>
                <td>{f.held}{f.held ? <small>{f.held_wrong} would have been wrong</small> : null}</td><td>{f.missed}</td>
                <td>{f.right + f.wrong ? `${f.worst}%` : "no cases"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="hint">Worst case: with so few cases the true share right could be this low (95% Wilson interval). Test on more of your own calls before you trust a “Yes”.</p>
      <Cases name="Clear but wrong: what the checks did not catch" rows={wrong} />
      <Cases name="Held by the checks" rows={held} />
    </section>
  );
}

function Cases({ name, rows }: { name: string; rows: Score["cases"] }) {
  if (!rows.length) return null;
  return (
    <details>
      <summary>{name} ({rows.length})</summary>
      <div className="scroll">
        <table>
          <thead><tr><th>Past call</th><th>The reader said</th><th>From the words</th><th>Right answer</th></tr></thead>
          <tbody>{rows.map((c, i) => <tr key={i}><td>{c.call}</td><td>{c.label}: {c.value}</td><td>“{c.quote}”{c.why && <small>{c.why}</small>}</td><td>{c.truth}</td></tr>)}</tbody>
        </table>
      </div>
    </details>
  );
}
