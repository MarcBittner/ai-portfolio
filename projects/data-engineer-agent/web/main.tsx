import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { Run } from "../src/agent.js";
import type { ActionName, Role } from "../src/actions.js";
import type { EvalCase } from "../src/evals.js";
import type { Asset, Edge } from "../src/warehouse.js";

type Catalog = {
  assets: Asset[];
  edges: Edge[];
  piiColumns: string[];
  scenarios: Record<string, { title: string; alert: string }>;
  actions: Record<ActionName, { label: string; risk: string; approver: Role; touches: string }>;
};

const session = crypto.randomUUID();

async function api<T>(path: string, data?: unknown): Promise<{ ok: boolean; data: T & { error?: string; run?: Run } }> {
  const res = await fetch(path, {
    method: data ? "POST" : "GET",
    headers: { "content-type": "application/json", "x-session": session },
    body: data ? JSON.stringify(data) : undefined,
  });
  return { ok: res.ok, data: await res.json() };
}

function App() {
  const [catalog, setCatalog] = useState<Catalog>();
  const [run, setRun] = useState<Run>();
  const [role, setRole] = useState<Role>("operator");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [request, setRequest] = useState("Revenue and order count by plan");
  const [evals, setEvals] = useState<EvalCase[]>();
  const [modelPlan, setModelPlan] = useState(false);

  useEffect(() => {
    void api<Catalog>("/api/catalog").then((r) => setCatalog(r.data));
  }, []);
  useEffect(() => {
    if (!run || (!run.pending && run.narrative.state !== "writing")) return;
    const t = setTimeout(async () => {
      const r = await api<Run>(`/api/runs/${run.id}`);
      if (r.ok) setRun((cur) => (cur?.id === run.id ? r.data : cur));
    }, 1500);
    return () => clearTimeout(t);
  }, [run]);

  const start = async (label: string, path: string, data: unknown) => {
    setBusy(label);
    setError("");
    setRun(undefined);
    try {
      const r = await api<Run>(path, data);
      if (r.ok) setRun(r.data);
      else setError(r.data.error ?? "request failed");
    } catch {
      setError("request failed, try again");
    }
    setBusy("");
  };
  const decide = async (proposalId: string, approve: boolean) => {
    setError("");
    const r = await api<Run>(`/api/runs/${run!.id}/decisions`, { proposalId, role, approve });
    if (r.ok) setRun(r.data);
    else {
      setError(r.data.error ?? "refused");
      if (r.data.run) setRun(r.data.run);
    }
  };

  if (!catalog) return <p>Loading…</p>;
  const hit = new Set(run?.kind === "incident" ? [...run.anomalies.map((a) => a.table), ...(run.anomalies.length ? run.impact.map((i) => i.name) : [])] : []);
  const spend = run?.trace.reduce((s, t) => s + (t.costUsd ?? 0), 0) ?? 0;
  const elapsed = run?.trace.reduce((s, t) => s + t.ms, 0) ?? 0;

  return (
    <>
      <header>
        <h1>Data engineer agent</h1>
        <p>
          An agent that builds data pipelines, spots broken loads, traces what they break downstream, and waits for a person before it touches customer data. Sample warehouse,
          invented records.
        </p>
      </header>

      <section>
        <h2>1 · Investigate an incident</h2>
        <div className="row">
          {Object.entries(catalog.scenarios).map(([id, s]) => (
            <button key={id} id={id} disabled={!!busy} onClick={() => start(s.title, "/api/incidents", { scenario: id, modelPlan })}>
              {s.title}
            </button>
          ))}
        </div>
        <label>
          <input type="checkbox" checked={modelPlan} onChange={(e) => setModelPlan(e.target.checked)} /> Let the model plan the steps (slower; unchecked, a rule plan runs at once)
        </label>
        <h2>2 · Or ask for a new pipeline</h2>
        <form
          className="row"
          onSubmit={(e) => {
            e.preventDefault();
            void start("Drafting the pipeline", "/api/pipelines", { request });
          }}
        >
          <input aria-label="Pipeline request" value={request} maxLength={300} onChange={(e) => setRequest(e.target.value)} />
          <button disabled={!!busy || !request.trim()}>Draft pipeline</button>
        </form>
        {busy && <p className="busy">{busy}…</p>}
        {error && <p className="error" role="alert">{error}</p>}
      </section>

      {run && (
        <>
          <section id="result">
            <h2>{run.title}</h2>
            {run.pending && <p className="busy">The agent is working. The model runs on a small CPU and can take a minute or two.</p>}
            {run.kind === "incident" && !run.pending && (
              <>
                {run.anomalies.length === 0 ? (
                  <p className="good">All checks pass. {run.proposals.length ? "The repair is verified." : "Nothing to change."}</p>
                ) : (
                  <ul>
                    {run.anomalies.map((a) => (
                      <li key={a.table + a.kind} className="bad">
                        <b>{a.table}</b> {a.kind.replace("_", " ")}: {a.observed} (expected {a.expected})
                      </li>
                    ))}
                  </ul>
                )}
                <p className="note">
                  {run.narrative.state === "writing" ? "The model is writing the summary…" : run.narrative.text}
                  <small>{run.narrative.label && ` Written by: ${run.narrative.label}`}</small>
                </p>
              </>
            )}
            {run.draft && (
              <>
                <pre>{run.draft.sql}</pre>
                <p>
                  {run.draft.source === "model" ? "Drafted by the model and passed the SQL guard." : `Model draft refused (${run.draft.rejected}); a reviewed template is shown.`} Dry run:{" "}
                  {run.draft.rows} rows. <small>{run.narrative.label}</small>
                </p>
              </>
            )}
          </section>

          {run.proposals.length > 0 && (
            <section id="approvals">
              <h2>Waiting for a person</h2>
              <label>
                Your role{" "}
                <select value={role} onChange={(e) => setRole(e.target.value as Role)}>
                  <option>viewer</option>
                  <option>operator</option>
                  <option>admin</option>
                </select>
              </label>
              {run.proposals.map((p) => {
                const a = catalog.actions[p.action];
                return (
                  <article key={p.id} data-action={p.action}>
                    <div>
                      <b>{a.label}</b> <span className={a.risk === "high" ? "tag high" : "tag"}>{a.risk} risk · needs {a.approver}</span>
                      <p>
                        Touches {a.touches}. {p.why}.
                      </p>
                      {p.result && <p className="good">{p.result}</p>}
                    </div>
                    {p.status === "waiting" ? (
                      <div className="row">
                        <button onClick={() => decide(p.id, true)}>Approve</button>
                        <button className="quiet" onClick={() => decide(p.id, false)}>
                          Reject
                        </button>
                      </div>
                    ) : (
                      <span className="tag">
                        {p.status} by {p.by}
                      </span>
                    )}
                  </article>
                );
              })}
            </section>
          )}

          <section id="trace">
            <h2>Trace</h2>
            <p>
              Planned by {run.plannedBy}. {Math.round(elapsed)} ms in total. Model cost at a reference hosted price: ${spend.toFixed(6)}.
            </p>
            <table>
              <thead>
                <tr>
                  <th>Step</th>
                  <th>Type</th>
                  <th>ms</th>
                  <th>Tokens</th>
                  <th>Outcome</th>
                </tr>
              </thead>
              <tbody>
                {run.trace.map((t, i) => (
                  <tr key={i} className={t.ok ? "" : "bad"}>
                    <td>{t.name}</td>
                    <td>{t.kind}</td>
                    <td>{t.ms}</td>
                    <td>{t.tokensIn ? `${t.tokensIn} in / ${t.tokensOut} out` : ""}</td>
                    <td>{t.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </>
      )}

      <section id="catalog">
        <h2>Catalog and lineage</h2>
        <p>Personal-data columns ({catalog.piiColumns.join(", ")}) are never sent to the model or selected by a drafted pipeline.</p>
        <table>
          <thead>
            <tr>
              <th>Asset</th>
              <th>Type</th>
              <th>Owner</th>
              <th>Feeds</th>
            </tr>
          </thead>
          <tbody>
            {catalog.assets.map((a) => (
              <tr key={a.name} className={hit.has(a.name) ? "bad" : ""}>
                <td title={a.description}>{a.name}</td>
                <td>{a.kind.replace("_", " ")}</td>
                <td>{a.owner}</td>
                <td>{catalog.edges.filter((e) => e.from === a.name).map((e) => e.to).join(", ")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section id="evals">
        <h2>Evals</h2>
        <button onClick={async () => setEvals((await api<EvalCase[]>("/api/evals")).data)}>Run the eval suite</button>
        {evals && (
          <>
            <p className={evals.every((c) => c.pass) ? "good" : "bad"}>
              {evals.filter((c) => c.pass).length} of {evals.length} cases pass. The same suite gates every change in CI.
            </p>
            <table>
              <tbody>
                {evals.map((c) => (
                  <tr key={c.group + c.name} className={c.pass ? "" : "bad"}>
                    <td>{c.pass ? "pass" : "FAIL"}</td>
                    <td>{c.group}</td>
                    <td>{c.name}</td>
                    <td>{c.got}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
      </section>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
