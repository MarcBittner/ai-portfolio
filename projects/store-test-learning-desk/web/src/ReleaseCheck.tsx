import { useEffect, useRef, useState } from "react";
import { post, Refused } from "./api";
import type { Replay, Rules } from "./types";
import { pct, RULES } from "./view";

const HEAD = { release: "It may replace the win library", shadow: "Run it silently first", blocked: "Do not release", too_little: "Too few tests to tell" };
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
        <h2>May this learner replace the old habit?</h2>
        <p>The ledger is replayed in date order. Each test is predicted from earlier tests only, then compared with what came back.</p>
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
          <div className="scroll">
            <table>
              <thead><tr><th>Method</th><th>Average miss, in points</th><th className="n">Promised minus delivered</th></tr></thead>
              <tbody>{d.methods.map((m, i) => (
                <tr key={m.name} className={i === 0 ? "on" : ""}><td>{m.name}</td>
                  <td className="miss"><i style={{ width: `${(m.miss / worst) * 45}%` }} />{m.miss.toFixed(2)}</td>
                  <td className="n">{m.bias > 0 ? "+" : "−"}{Math.abs(m.bias).toFixed(2)}</td></tr>
              ))}</tbody>
            </table>
          </div>
          <details>
            <summary>Show all {d.rows.length} predictions</summary>
            <div className="scroll tall">
              <table>
                <thead><tr><th>Test</th><th>Store</th><th>Change</th><th className="n">Win library</th><th className="n">This learner</th><th className="n">80% range</th><th className="n">Came back</th></tr></thead>
                <tbody>{d.rows.map((r) => (
                  <tr key={r.test_id} className={r.inside ? "" : "missed"}><td>{r.test_id}</td><td>{r.store}</td><td>{r.play}</td><td className="n">{pct(r.library)}</td>
                    <td className="n">{pct(r.learner)}</td><td className="n">{pct(r.low)} to {pct(r.high)}</td><td className="n"><b>{pct(r.actual)}</b>{r.inside ? "" : " outside"}</td></tr>
                ))}</tbody>
              </table>
            </div>
          </details>
        </section>
      )}
    </>
  );
}
