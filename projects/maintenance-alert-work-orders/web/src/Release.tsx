import { useState } from "react";
import { call } from "./api";
import type { Board, Gate } from "./types";

export function Release({ board, onChange }: { board: Board; onChange: () => void }) {
  const [picked, setPicked] = useState("");
  const [gate, setGate] = useState<Gate>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const candidate = picked || Object.keys(board.versions).find((v) => v !== board.version)!;

  async function run(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  }

  const show = (v: number, percent: boolean) => (percent ? `${Math.round(v * 100)}%` : String(v));
  return (
    <section>
      <h2>Release check</h2>
      <p className="muted">A new version replaces production only if no quality measure drops and it stays within the time and prompt size budgets. It runs both on the same labelled machines.</p>
      <div className="row">
        <label>Candidate{" "}
          <select value={candidate} onChange={(e) => { setPicked(e.target.value); setGate(undefined); }}>
            {Object.entries(board.versions).filter(([k]) => k !== board.version).map(([k, v]) => <option key={k} value={k}>{k}: {v}</option>)}
          </select>
        </label>
        <button disabled={busy} onClick={() => run(async () => setGate(await call<Gate>(`/api/releases/${candidate}/check`, undefined, "POST")))}>
          {busy ? "Running…" : "Run release check"}
        </button>
      </div>
      {error && <p role="alert">{error}</p>}
      {gate && (
        <>
          <div className="scroll">
            <table>
              <thead><tr><th>Measure ({gate.cases} test cases)</th><th>Production {gate.production}</th><th>Candidate {gate.candidate}</th><th>Result</th></tr></thead>
              <tbody>
                {gate.rows.map((r) => (
                  <tr key={r.name}>
                    <td>{r.name}{r.limit ? `, limit ${r.limit}` : ""}</td>
                    <td>{show(r.production, r.percent)}</td>
                    <td>{show(r.candidate, r.percent)}</td>
                    <td><span className={r.passed ? "tag ok" : "tag bad"}>{r.passed ? "Pass" : "Fail"}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {gate.passed
            ? <button onClick={() => run(async () => { await call(`/api/releases/${gate.candidate}/promote`, undefined, "POST"); setGate(undefined); setPicked(""); onChange(); })}>Promote {gate.candidate}</button>
            : <p role="status"><b>Blocked.</b> {gate.candidate} does not go to production.</p>}
        </>
      )}
    </section>
  );
}
