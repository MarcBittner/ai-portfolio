import { useEffect, useRef, useState } from "react";
import { post, Refused } from "./api";
import type { Replay, Rules } from "./types";
import { pct, RULES } from "./view";

const HEAD = { release: "It may replace the old habit", shadow: "Run it silently first", blocked: "Do not release", too_little: "Too few tests to tell" };
const STATE = { pass: "Met", open: "Not proven", fail: "Failed" };

export function ReleaseCheck({ csv, rules, onRules }: { csv: string; rules: Rules; onRules: (r: Rules) => void }) {
  const [d, setD] = useState<Replay | null>(null);
  const [busy, setBusy] = useState(true);
  const [problems, setProblems] = useState<string[]>([]);
  const latest = useRef(0);
  useEffect(() => {
    const mine = ++latest.current;
    setBusy(true);
    post<Replay>("/api/replay", { csv, rules })
      .then((r) => { if (mine === latest.current) { setD(r); setProblems([]); setBusy(false); } })
      .catch((e) => { if (mine === latest.current) { setProblems(e instanceof Refused ? e.problems : [String(e)]); setBusy(false); } });
  }, [csv, rules]);
  const worst = d ? Math.max(...d.methods.map((m) => m.miss), 0.01) : 1;

  return (
    <>
      <section className="gate">
        <h2>May this desk replace averaging past winners?</h2>
        <p>The ledger is replayed in date order. Each test is predicted from earlier tests only, then compared with what came back.
          "This learner" is the method behind the desk's estimates.</p>
        {problems.length > 0 && <div className="alert" role="alert">{problems.join(" ")}</div>}
        {d && (
          <div className={`verdict ${d.verdict} ${busy ? "busy" : ""}`} role="status" aria-busy={busy}>
            <h3>{HEAD[d.verdict]}</h3>
            <p>{d.text}</p>
          </div>
        )}
        {!d && busy && <p className="muted">Replaying the ledger…</p>}
      </section>
      <div className="two">
        <section>
          <h2>What the learner may use</h2>
          <p className="muted">Switch a rule off and see what it was protecting. The setting also applies to the other screens.</p>
          {RULES.map((r) => (
            <label className="rule" key={r.key}>
              <input type="checkbox" checked={rules[r.key]} onChange={(e) => onRules({ ...rules, [r.key]: e.target.checked })} />
              <span><b>{r.name}</b><br />{r.why}</span>
            </label>
          ))}
        </section>
        {d && d.checks.length > 0 && (
          <section className={busy ? "busy" : ""}>
            <h2>Four checks on {d.scored} replayed tests</h2>
            <ul className="checks">
              {d.checks.map((c) => <li key={c.name} className={c.state === "pass" ? "ok" : c.state === "open" ? "open" : "bad"}>
                <b>{STATE[c.state]}</b> {c.name}. <span>{c.detail}</span></li>)}
            </ul>
          </section>
        )}
      </div>
      {d && d.methods.length > 0 && (
        <section className={busy ? "busy" : ""}>
          <h2>How far off each method was</h2>
          <p className="muted">The invented sample was picked because it passes. It is one of 40 random draws made the same way: 23 pass,
            and 17 are told to run silently first.</p>
          <div className="scroll">
            <table className="stack">
              <thead><tr><th>Method</th><th>Average miss, in points</th><th className="n">Promised minus delivered</th></tr></thead>
              <tbody>{d.methods.map((m, i) => (
                <tr key={m.name} className={i === 0 ? "on" : ""}><td><b>{m.name}</b></td>
                  <td className="miss" data-label="Average miss, in points"><i style={{ width: `${(m.miss / worst) * 45}%` }} />{m.miss.toFixed(2)}</td>
                  <td className="n" data-label="Promised minus delivered">{m.bias > 0 ? "+" : "−"}{Math.abs(m.bias).toFixed(2)}</td></tr>
              ))}</tbody>
            </table>
          </div>
          <details>
            <summary>Show all {d.rows.length} predictions</summary>
            <div className="scroll tall">
              <table className="stack">
                <thead><tr><th>Test</th><th>Store</th><th>Change</th><th className="n">Past winners</th><th className="n">This learner</th><th className="n">80% range</th><th className="n">Came back</th></tr></thead>
                <tbody>{d.rows.map((r) => (
                  <tr key={r.test_id} className={r.inside ? "" : "missed"}><td><b>{r.test_id}</b></td><td data-label="Store">{r.store}</td><td data-label="Change">{r.play}</td><td className="n" data-label="Past winners">{pct(r.library)}</td>
                    <td className="n" data-label="This learner">{pct(r.learner)}</td><td className="n" data-label="80% range">{pct(r.low)} to {pct(r.high)}</td><td className="n" data-label="Came back"><b>{pct(r.actual)}</b>{r.inside ? "" : " outside"}</td></tr>
                ))}</tbody>
              </table>
            </div>
          </details>
        </section>
      )}
    </>
  );
}
