import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

const session = Math.random().toString(36).slice(2, 12);
async function api(path: string, body?: unknown) {
  const r = await fetch("/api" + path, { method: body === undefined ? "GET" : "POST", headers: { "x-session": session }, body: body === undefined ? undefined : JSON.stringify(body) });
  return { status: r.status, json: await r.json() };
}

type State = any;

function Audit({ st, reload }: { st: State; reload: () => void }) {
  const decided = new Map<string, string>(st.reviews.map((r: any) => [r.claimId, r.decision]));
  const decide = async (claimId: string, decision: string) => { await api("/review", { claimId, decision }); reload(); };
  const s = st.summary;
  return (
    <div>
      <div className="card"><h2>Payment integrity queue</h2>
        <p className="note">Code flags a claim and says why. A person makes the final call; nothing is recovered until a reviewer upholds it.</p>
        <p><b>{s.findings}</b> findings · <b>{s.reviewed}</b> reviewed · at risk <b>${s.atRisk}</b> · recoverable so far <b className="ok">${s.recoverable}</b></p>
        <table><thead><tr><th>Claim</th><th>Rule</th><th>Why</th><th>At risk</th><th>Decision</th></tr></thead><tbody>
          {st.findings.map((f: any) => (
            <tr key={f.claimId + f.rule} data-testid={"finding-" + f.claimId}><td>{f.claimId}</td><td><span className="tag">{f.rule}</span></td><td>{f.why}</td><td>${f.amountAtRisk}</td>
              <td>
                <button className={"act" + (decided.get(f.claimId) === "uphold" ? " fill" : "")} onClick={() => decide(f.claimId, "uphold")}>Uphold</button>
                <button className={"act bad" + (decided.get(f.claimId) === "release" ? " fill" : "")} onClick={() => decide(f.claimId, "release")}>Release claim</button>
              </td></tr>))}
        </tbody></table>
      </div>
    </div>
  );
}

function Platform({ st, reload }: { st: State; reload: () => void }) {
  const [out, setOut] = useState<any>(null);
  const ask = async (dataset: string, fields: string[]) => { setOut((await api("/platform/query", { dataset, fields })).json); reload(); };
  return (
    <div>
      <div className="card"><h2>Data comes through the platform's abstraction</h2>
        <p className="note">The app never reads tables directly. It asks a governed dataset for named fields. When a field is not exposed, the app does not work around it: it records a gap for the platform team.</p>
        <table><thead><tr><th>Dataset</th><th>Exposed fields</th><th>Owner</th></tr></thead><tbody>
          {st.datasets.map((d: any) => <tr key={d.name}><td>{d.name}</td><td>{d.fields.join(", ")}</td><td>{d.owner}</td></tr>)}
        </tbody></table>
        <p>
          <button className="act fill" onClick={() => ask("claims.line", ["id", "code", "billed"])}>Read claim lines (exposed)</button>
          <button className="act bad" onClick={() => ask("claims.line", ["id", "networkStatus"])}>Read network status (not exposed)</button>
        </p>
        {out && <pre>{JSON.stringify(out, null, 2)}</pre>}
      </div>
      <div className="card"><h2>Gaps flagged to the platform team</h2>
        {st.gaps.length === 0 ? <p className="note">None yet. Try the second button above.</p> :
          <table><tbody>{st.gaps.map((g: any) => <tr key={g.id}><td>#{g.id}</td><td>{g.need}</td><td><span className="tag">{g.status}</span></td></tr>)}</tbody></table>}
      </div>
    </div>
  );
}

function Release({ st, reload }: { st: State; reload: () => void }) {
  const [err, setErr] = useState("");
  const call = async (path: string, body?: unknown) => { const r = await api(path, body ?? {}); setErr(r.status >= 400 ? r.json.error : ""); reload(); };
  const d = st.deploy;
  return (
    <div>
      <div className="card"><h2>Ship it: canary release with SLO gates</h2>
        <p className="note">Live: <b>{st.live}</b>. SLO: errors ≤ {st.slo.maxErrorRate}%, p95 ≤ {st.slo.maxP95} ms. Each step widens traffic only if the last step held.</p>
        <p>{st.versions.map((v: any) => <button key={v.id} className="act" disabled={v.id === st.live} title={v.note} onClick={() => call("/deploy", { version: v.id })}>Deploy {v.id}</button>)}</p>
        <ul className="note">{st.versions.map((v: any) => <li key={v.id}>{v.id}: {v.note}</li>)}</ul>
        {err && <p className="warn">{err}</p>}
      </div>
      {d && <div className="card"><h2>Deploy {d.version} <span className="tag" data-testid="deploy-status">{d.status}</span></h2>
        <table><thead><tr><th>Traffic</th><th>Error rate</th><th>p95</th><th>SLO</th></tr></thead><tbody>
          {d.points.map((p: any) => <tr key={p.pct}><td>{p.pct}%</td><td>{p.errorRate}%</td><td>{p.p95} ms</td><td className={p.ok ? "ok" : "warn"}>{p.ok ? "held" : "breached"}</td></tr>)}
        </tbody></table>
        <p>
          <button className="act fill" disabled={d.status !== "in-progress"} onClick={() => call("/deploy/advance")}>Widen traffic</button>
          <button className="act bad fill" disabled={d.status !== "halted"} onClick={() => call("/deploy/rollback")}>Roll back</button>
        </p>
        <pre>{d.log.join("\n")}</pre>
      </div>}
    </div>
  );
}

function App() {
  const [st, setSt] = useState<State>(null);
  const [tab, setTab] = useState("audit");
  const reload = useCallback(async () => setSt((await api("/state")).json), []);
  useEffect(() => { reload(); }, [reload]);
  if (!st) return <main>Loading…</main>;
  return (
    <main>
      <h1>Claim audit app, built on a governed data layer and shipped with a rollback</h1>
      <p className="lead">A health-plan payment-integrity app in three parts: the feature a reviewer uses, the platform abstraction it reads through, and the release path that keeps it accountable in production. Try it in this order: queue, then platform, then release v1.5.0 and watch it get rolled back.</p>
      <div className="tabs">{[["audit", "1 · Review queue"], ["platform", "2 · Platform data"], ["release", "3 · Ship and roll back"]].map(([k, l]) =>
        <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{l}</button>)}
        <button onClick={async () => { await api("/reset", {}); reload(); }}>Reset</button></div>
      {tab === "audit" && <Audit st={st} reload={reload} />}
      {tab === "platform" && <Platform st={st} reload={reload} />}
      {tab === "release" && <Release st={st} reload={reload} />}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
