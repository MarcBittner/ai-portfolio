import { useEffect, useState } from "react";
import { type Catalog, chooser, type Run, show } from "./logic";

type Checks = { passed: number; total: number; rows: Record<string, string | number | boolean>[] };

async function call<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body === undefined ? undefined : {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail ?? res.statusText);
  return data as T;
}

export function App() {
  const [catalog, setCatalog] = useState<Catalog>();
  const [hospital, setHospital] = useState("northfield");
  const [agent, setAgent] = useState("diversion");
  const [run, setRun] = useState<Run>();
  const [checks, setChecks] = useState<Checks>();
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    call<Catalog>("/api/catalog").then(setCatalog, (e) => setError(e.message));
  }, []);

  async function act<T>(label: string, work: () => Promise<T>, done: (v: T) => void) {
    setBusy(label);
    setError("");
    try {
      done(await work());
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy("");
  }

  const start = (key: string, bad = false, at = hospital) => {
    setAgent(key);
    setRun(undefined);
    void act("Agent running", () => call<Run>("/api/runs", { agent: key, hospital: at, bad_reply: bad }), setRun);
  };

  if (!catalog) return <main><p>{error || "Loading"}</p></main>;
  const current = catalog.hospitals.find((h) => h.key === hospital)!;

  return (
    <main>
      <h1>One agent runtime for hospital pharmacy</h1>
      <p>
        Diversion, shortage and purchasing agents share one engine, one set of tools and one rule: nothing is filed
        until a person approves it. All data is invented.
      </p>

      <label>
        Hospital{" "}
        <select value={hospital} disabled={!!busy} onChange={(e) => { setHospital(e.target.value); setRun(undefined); }}>
          {catalog.hospitals.map((h) => <option key={h.key} value={h.key}>{h.name} ({h.beds} beds)</option>)}
        </select>
      </label>

      <div className="agents">
        {catalog.agents.map((a) => (
          <section key={a.key} className={a.key === agent ? "card picked" : "card"}>
            <small>{a.product}</small>
            <h2>{a.name}</h2>
            <p>{a.goal}</p>
            {!current.agents.includes(a.key) && <p className="off">Not enabled at this hospital</p>}
            <button disabled={!!busy} onClick={() => start(a.key)}>Run {a.name.toLowerCase()}</button>
          </section>
        ))}
      </div>

      <p>
        <button className="secondary" disabled={!!busy} onClick={() => start(agent, true)}>
          Send a bad model reply
        </button>{" "}
        The first step of the selected agent gets a model answer asking to file a price dispute.
      </p>

      {busy && <p role="status">{busy}…</p>}
      {error && <p className="off" role="alert">{error}</p>}

      {run && (
        <section className="card">
          <h2>Run {run.id}: {run.status}</h2>
          <p className="summary">{run.summary}</p>
          {run.pending && (
            <p>
              <button disabled={!!busy} onClick={() =>
                void act("Filing", () => call<Run>(`/api/runs/${run.id}/approve`, {}), setRun)}>
                Approve: {run.pending.description.toLowerCase()}
              </button>
            </p>
          )}
          {run.steps.length > 0 && (
            <>
              <p className="note">
                {run.model_answered
                  ? "A small language model proposed the steps. The runtime checked each one."
                  : "No model answered, so the runtime followed the agent's own order."}
                {" "}The text above is built from the tool results by code.
              </p>
              <div className="scroll">
                <table>
                  <thead><tr><th>Tool call</th><th>Chosen by</th><th>Result</th></tr></thead>
                  <tbody>
                    {run.steps.map((s) => (
                      <tr key={s.tool}>
                        <td><code>{s.tool}</code></td>
                        <td>
                          {chooser(s)}
                          {s.refused && <div className="off">Refused "{s.refused.asked}": {s.refused.reason}</div>}
                        </td>
                        <td>{show(s.output)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </section>
      )}

      <h2>Shared tools</h2>
      <div className="scroll">
        <table>
          <thead><tr><th>Tool</th><th>What it does</th><th>Used by</th><th>Access</th></tr></thead>
          <tbody>
            {catalog.tools.map((t) => (
              <tr key={t.name}>
                <td><code>{t.name}</code></td>
                <td>{t.description}</td>
                <td>{t.used_by.join(", ")}</td>
                <td>{t.writes ? "needs approval" : "read only"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2>Release checks</h2>
      <p>Every agent at every hospital, with no model, a model that reorders steps and a model that misbehaves.</p>
      <button disabled={!!busy} onClick={() => void act("Checking", () => call<Checks>("/api/checks"), setChecks)}>
        Run release checks
      </button>
      {checks && (
        <>
          <p><strong>{checks.passed} of {checks.total} passed</strong></p>
          <div className="scroll">
            <table>
              <thead><tr><th>Hospital</th><th>Agent</th><th>Model</th><th>Expected</th><th>Refused</th><th>Result</th></tr></thead>
              <tbody>
                {checks.rows.map((r, i) => (
                  <tr key={i}>
                    <td>{r.hospital}</td><td>{r.agent}</td><td>{r.model}</td><td>{r.expected}</td>
                    <td>{r.refused}</td><td>{r.passed ? "pass" : "FAIL"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </main>
  );
}
