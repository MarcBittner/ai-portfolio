import { useEffect, useState } from "react";
import { api, type Change, type Impact, type Pod, type Run } from "./api";
import { HARMS, OUTCOMES, problem, unsafePods } from "./view";

export default function App() {
  const [pods, setPods] = useState<Pod[]>([]);
  const [changes, setChanges] = useState<Change[]>([]);
  const [shared, setShared] = useState<Record<string, boolean>>({});
  const [runs, setRuns] = useState<Record<string, Run>>({});
  const [open, setOpen] = useState("claims");
  const [impact, setImpact] = useState<Impact | null>(null);
  const [error, setError] = useState("");

  const fail = (e: unknown) => setError(String(e));
  const load = (key: string, on: boolean) =>
    api.run(key, on).then((r) => setRuns((all) => ({ ...all, [key]: r }))).catch(fail);

  useEffect(() => {
    api.pods().then((list) => {
      setPods(list);
      list.forEach((p) => load(p.key, false));
    }).catch(fail);
    api.changes().then(setChanges).catch(fail);
  }, []);

  const move = (keys: string[], on: boolean) => {
    setShared((s) => ({ ...s, ...Object.fromEntries(keys.map((k) => [k, on])) }));
    keys.forEach((k) => load(k, on));
  };

  const all = pods.map((p) => runs[p.key]).filter(Boolean);
  const unsafe = unsafePods(all.map((r) => r.totals));
  const pod = pods.find((p) => p.key === open);
  const run = runs[open];

  return (
    <main>
      <header>
        <h1>Three pods exchange patient records. Do they all do it safely?</h1>
        <p>
          Each pod built its own pipeline. Move them to one shared pattern (contract, tokenize, match, access policy,
          delivery, audit) and compare on the same records. All patients and partners are invented.
        </p>
      </header>
      {error && <p className="error">{error}</p>}

      <section>
        <div className="bar">
          <h2>Pods</h2>
          <span className={unsafe ? "badge bad" : "badge good"}>
            {all.length < pods.length || !pods.length ? "Running" : unsafe ? `${unsafe} of ${pods.length} pods unsafe` : "All pods safe"}
          </span>
          <button onClick={() => move(pods.map((p) => p.key), true)}>Move all pods to the shared pattern</button>
          <button className="quiet" onClick={() => move(pods.map((p) => p.key), false)}>Reset</button>
        </div>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Pod</th>
                <th>Pipeline</th>
                {HARMS.map(([k, label]) => <th key={k} className="num">{label}</th>)}
              </tr>
            </thead>
            <tbody>
              {pods.map((p) => (
                <tr key={p.key} className={p.key === open ? "selected" : ""}>
                  <td>
                    <button className="link" onClick={() => setOpen(p.key)}>{p.name}</button>
                    <small>{p.serves}</small>
                  </td>
                  <td>
                    <button className={shared[p.key] ? "toggle on" : "toggle"} onClick={() => move([p.key], !shared[p.key])}>
                      {shared[p.key] ? "Shared pattern" : "Own pipeline"}
                    </button>
                  </td>
                  {HARMS.map(([k]) => {
                    const n = runs[p.key]?.totals[k] as number | undefined;
                    return <td key={k} className={n ? "num bad" : "num"}>{n ?? "…"}</td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {pod && run && (
        <section>
          <div className="bar">
            <h2>{pod.name}: {run.shared ? "shared pattern" : "own pipeline"}</h2>
            <span className="muted">Purpose of use: {pod.purpose}. {run.totals.delivered} of {run.totals.requests} delivered.</span>
          </div>
          <div className="scroll">
            <table>
              <thead>
                <tr><th>Request</th><th>Patient asked for</th><th>Outcome</th><th>What happened</th><th>Fields sent</th></tr>
              </thead>
              <tbody>
                {run.rows.map((r) => (
                  <tr key={r.request_id}>
                    <td>{r.request_id}</td>
                    <td>{r.patient}</td>
                    <td>{OUTCOMES[r.outcome] ?? r.outcome}</td>
                    <td className={!run.shared && problem(r) ? "bad" : ""}>{problem(r)}</td>
                    <td className="fields">{r.payload ? Object.keys(r.payload).join(", ") : "none"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <details>
            <summary>What the pod writes: its adapter</summary>
            <ul>
              {Object.entries(pod.mapping).map(([to, from]) => <li key={to}><code>{from}</code> becomes <code>{to}</code></li>)}
              <li>Birth date format: <code>{pod.date_format}</code></li>
              <li>Sends purpose of use: {pod.sends_purpose ? "yes" : "no"}</li>
            </ul>
          </details>
          {run.shared && (
            <details>
              <summary>Audit trail: {run.audit.length} entries, hash chain {run.audit_verified ? "verified" : "broken"}</summary>
              <div className="scroll">
                <table>
                  <thead><tr><th>#</th><th>Request</th><th>Stage</th><th>Detail</th><th>Hash</th></tr></thead>
                  <tbody>
                    {run.audit.map((a) => (
                      <tr key={a.seq}><td>{a.seq}</td><td>{a.request_id}</td><td>{a.stage}</td><td>{a.detail}</td><td><code>{a.hash}</code></td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          )}
        </section>
      )}

      <section>
        <h2>Change the pattern</h2>
        <p className="muted">A shared pattern is only safe to change if you know who breaks. Each preview reruns all three pods.</p>
        <div className="bar">
          {changes.map((c) => (
            <button key={c.key} className={impact?.key === c.key ? "toggle on" : "toggle"} onClick={() => api.impact(c.key).then(setImpact).catch(fail)}>
              {c.title}
            </button>
          ))}
        </div>
        {impact && (
          <>
            <p><strong>Why:</strong> {impact.why}</p>
            <div className="scroll">
              <table>
                <thead><tr><th>Pod</th><th className="num">Requests that break</th><th>Cause</th><th>Work before rollout</th></tr></thead>
                <tbody>
                  {impact.pods.map((p) => (
                    <tr key={p.key}>
                      <td>{p.name}</td>
                      <td className={p.broken ? "num bad" : "num"}>{p.broken} of {p.requests}</td>
                      <td>{p.reason || "Nothing changes"}</td>
                      <td>{p.work || "None"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p><strong>Rollout order:</strong> ship to {impact.ship_first.join(" and ")} now. Then {impact.fix_first.join(", then ")}, after the work above.</p>
          </>
        )}
      </section>
      <footer>REST API at <a href="/docs">/docs</a>. GraphQL at <a href="/graphql">/graphql</a>.</footer>
    </main>
  );
}
