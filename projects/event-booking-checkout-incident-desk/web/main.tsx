import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { Analysis, Proof, Scenario, State } from "../src/types";
import "./style.css";

const money = (cents: number) => "$" + (cents / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 3 });

const visit = Math.random().toString(36).slice(2);

async function api<T>(path: string, body?: object): Promise<T> {
  const res = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: { "x-visit": visit, "content-type": "application/json" },
    body: body && JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error ?? res.statusText);
  return data as T;
}

function App() {
  const [state, setState] = useState<State | null>(null);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [proof, setProof] = useState<Proof | null>(null);
  const [note, setNote] = useState<{ text: string; source: string } | null>(null);
  const [error, setError] = useState("");
  const [checkFirst, setCheckFirst] = useState(true);

  const run = (job: () => Promise<void>) => () => {
    setError("");
    job().catch((e: Error) => setError(e.message));
  };
  useEffect(run(async () => setState(await api<State>("api/state"))), []);

  const reset = (scenario: Scenario) =>
    run(async () => {
      setState(await api<State>("api/reset", { scenario }));
      setAnalysis(null);
      setProof(null);
      setNote(null);
      setCheckFirst(true);
    })();

  if (!state) return <main>{error || "Loading bookings…"}</main>;
  const h = state.health;
  const stuck = h.bookings - h.confirmed;
  const fixed = state.scenario === "bad-release" ? state.release === "2.14" : state.route === "Harbor Pay";

  return (
    <main>
      <h1>Checkout incident desk: event and travel bookings</h1>
      <p>Tickets, hotels and tours are failing at payment. Find the cause, prove the fix, and finish the stuck bookings without charging anyone twice. All data is invented.</p>
      <div className="row">
        <label htmlFor="incident">Incident</label>
        <select id="incident" value={state.scenario} onChange={(e) => reset(e.target.value as Scenario)}>
          <option value="bad-release">A new checkout release</option>
          <option value="provider-timeout">A payment provider timing out</option>
        </select>
        <button onClick={() => reset(state.scenario)}>Start over</button>
      </div>

      <div className={"banner " + (h.successPct < h.targetPct || h.doubleCharges ? "bad" : "good")} role="status">
        {h.doubleCharges ? `Bookings are confirmed, but ${h.doubleCharges} were charged twice and need refunds.` : h.successPct < h.targetPct ? `Alert: only ${h.successPct}% of bookings are completing (target ${h.targetPct}%).` : `Recovered: ${h.successPct}% of bookings are complete.`}
      </div>

      <div className="stats">
        <div className="stat">Stuck bookings<b className={stuck ? "bad" : "good"}>{stuck}</b></div>
        <div className="stat">Money stuck<b>{money(Math.round(h.stuckCents))}</b></div>
        <div className="stat">Paid but not confirmed<b className={h.paidNotConfirmed ? "bad" : "good"}>{h.paidNotConfirmed}</b></div>
        <div className="stat">Charged twice<b className={h.doubleCharges ? "bad" : "good"}>{h.doubleCharges}</b></div>
      </div>

      <section className="card">
        <h2>1. Find the cause</h2>
        <button className="primary" onClick={run(async () => setAnalysis(await api<Analysis>("api/analysis")))}>Find root cause</button>
        {analysis && (
          <>
            <p>{analysis.cause ? <>Accepted: <b>{analysis.cause.label}</b></> : "No cause passes the checks: nothing is failing."}</p>
            <div className="scroll">
              <table>
                <thead><tr><th>Possible cause</th><th>Verdict</th><th>Failures covered</th><th>Fail rate inside</th><th>Fail rate elsewhere</th></tr></thead>
                <tbody>
                  {analysis.candidates.map((c) => (
                    <tr key={c.id} className={c.holds ? "holds" : ""}>
                      <td>{c.label}</td><td>{c.holds ? "Holds" : "Rejected"}</td><td>{c.explains} of {c.failures}</td><td>{c.failureRatePct}%</td><td>{c.restRatePct}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>

      <section className="card">
        <h2>2. Prove the fix, then ship it</h2>
        <div className="row">
          <button disabled={!analysis?.fix || fixed} onClick={run(async () => setProof(await api<Proof>("api/proof")))}>Run the test</button>
          <button className="primary" disabled={!analysis?.fix || !proof || fixed} onClick={run(async () => setState(await api<State>("api/fix", { id: analysis!.fix!.id })))}>
            {analysis?.fix?.label ?? "Apply the fix"}
          </button>
        </div>
        {proof && (
          <>
            <p>Replay of booking {proof.booking} in a sandbox:</p>
            {proof.runs.map((r) => (
              <p key={r.label} className={r.passed ? "good" : "bad"}>{r.passed ? "PASS" : "FAIL"}: {r.label} ({r.detail})</p>
            ))}
          </>
        )}
      </section>

      <section className="card">
        <h2>3. Recover and report</h2>
        <div className="row">
          <button className="primary" disabled={!fixed || stuck === 0} onClick={run(async () => setState(await api<State>("api/recover", { checkFirst })))}>Recover stuck bookings</button>
          <label><input type="checkbox" checked={checkFirst} onChange={(e) => setCheckFirst(e.target.checked)} /> Check the old provider before retrying</label>
          <button onClick={run(async () => setNote(await api("api/note", {})))}>Draft incident update</button>
        </div>
        {note && <><p>{note.text}</p><p className="muted">Written by: {note.source === "model" ? "language model, numbers checked by code" : "fixed template"}</p></>}
        {state.log.map((l, i) => <p key={i} className="muted">{l}</p>)}
      </section>

      {error && <div className="banner bad">{error}</div>}

      <section className="card">
        <h2>Stuck bookings ({stuck})</h2>
        {stuck === 0 ? <p>None.</p> : (
          <div className="scroll">
            <table>
              <thead><tr><th>Booking</th><th>What</th><th>People</th><th>Total</th><th>Provider</th><th>Release</th><th>Error</th></tr></thead>
              <tbody>
                {state.stuck.map((b) => (
                  <tr key={b.id}><td>{b.id}</td><td>{b.title}</td><td>{b.travellers}</td><td>{money(b.totalCents)}</td><td>{b.provider}</td><td>{b.release}</td><td className="bad">{b.error}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
