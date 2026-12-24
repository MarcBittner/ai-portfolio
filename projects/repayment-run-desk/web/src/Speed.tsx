import { useState } from "react";
import { call } from "./api";
import { count, millis } from "./format";
import type { Comparison, Plan } from "./types";

export function Speed() {
  const [result, setResult] = useState<Comparison>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function measure() {
    setBusy(true);
    setError("");
    try {
      setResult(await call<Comparison>("/api/members/M-3001/history-query"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const row = (name: string, plan: Plan) => (
    <tr>
      <td>{name}</td>
      <td className="num">{millis(plan.millis)}</td>
      <td className="num">{count(plan.rowsRead)}</td>
      <td className="num">{count(plan.pagesRead)}</td>
      <td>{plan.steps.join(" → ")}</td>
    </tr>
  );

  return (
    <section className="panel">
      <h2>A member’s last 20 transactions</h2>
      <p>The lookup behind every support question, measured by PostgreSQL on this server.</p>
      <button className="primary" disabled={busy} onClick={() => void measure()}>Measure the query</button>
      {error && <p className="error" role="alert">{error}</p>}
      {result && (
        <>
          <p>Table size: <strong>{count(result.tableRows)}</strong> rows.</p>
          <div className="scroll">
            <table>
              <thead>
                <tr><th>Run</th><th className="num">Time</th><th className="num">Rows read</th><th className="num">Pages read</th><th>Plan</th></tr>
              </thead>
              <tbody>
                {row("Without the index", result.withoutIndex)}
                {row("With the index", result.withIndex)}
              </tbody>
            </table>
          </div>
          <pre className="reply">{result.sql}</pre>
        </>
      )}
    </section>
  );
}
