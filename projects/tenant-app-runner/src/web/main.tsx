import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { Finding, Limits, Risk } from "../limits.js";
import type { Sizing } from "../llm.js";
import type { RunResult, TenantStats } from "../load.js";

interface App { id: string; title: string; prompt: string; traffic: number; source: string }
interface Deploy { refused: boolean; risk: Risk; findings: Finding[]; sizing?: Sizing }
interface Run { limits: Limits; clamped: string[]; off: RunResult; on: RunResult }

const LABELS: Record<keyof Limits, string> = {
  memoryMb: "Memory (MB)", timeoutMs: "Time per request (ms)", concurrency: "Requests at once", rps: "Requests per second",
};
const OUTCOMES: Record<string, string> = {
  ok: "served", error: "failed", timeout: "timed out", crashed: "lost in a crash",
  rate_limited: "rate limited", queue_full: "turned away (queue full)", paused: "held while the app was paused",
};

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error ?? `HTTP ${res.status}`);
  return data as T;
}

const summary = (s: TenantStats) =>
  Object.entries(s.outcomes).map(([k, v]) => `${v} ${OUTCOMES[k]}`).join(", ") +
  (s.restarts ? `; process restarted ${s.restarts}×` : "");

function Results({ run, app }: { run: Run; app: App }) {
  const tone = (s: TenantStats) => (s.okPct >= 99 && s.p95 < 250 ? "good" : "bad");
  const rows: [string, RunResult][] = [["Limits off (one shared process)", run.off], ["Limits on (one process per tenant)", run.on]];
  return (
    <section id="results">
      <h2>3. What the neighbor felt</h2>
      <p className="mute">
        A well-behaved shop on the same host got 20 requests a second while “{app.title}” got {app.traffic} a second, for 4
        seconds each way. Measured just now on this server.
      </p>
      <div className="scroll">
        <table>
          <thead><tr><th></th><th>Shop requests served</th><th>Shop slowest 5% (p95)</th><th>What happened to the noisy app</th></tr></thead>
          <tbody>
            {rows.map(([name, r]) => (
              <tr key={name}>
                <td>{name}</td>
                <td className={tone(r.neighbor)}>{r.neighbor.okPct}%</td>
                <td className={tone(r.neighbor)}>{r.neighbor.p95} ms</td>
                <td>{summary(r.noisy)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {run.clamped.map((c) => <p key={c} className="bad">Over the plan ceiling. {c}.</p>)}
    </section>
  );
}

function Page() {
  const [apps, setApps] = useState<App[]>([]);
  const [id, setId] = useState("report-export");
  const [deploy, setDeploy] = useState<Deploy>();
  const [limits, setLimits] = useState<Record<string, string>>({});
  const [run, setRun] = useState<Run>();
  const [working, setWorking] = useState("");
  const [error, setError] = useState("");
  const [useModel, setUseModel] = useState(true);
  const [rules, setRules] = useState<Record<string, { right: number; total: number }>>();

  useEffect(() => {
    fetch("/api/apps").then((r) => r.json()).then((d) => setApps(d.apps));
    fetch("/api/eval").then((r) => r.json()).then(setRules);
  }, []);

  const app = apps.find((a) => a.id === id);
  const choose = (next: string) => { setId(next); setDeploy(undefined); setRun(undefined); setError(""); };
  const doing = async (label: string, job: () => Promise<void>) => {
    setWorking(label); setError("");
    try { await job(); } catch (e) { setError((e as Error).message); }
    setWorking("");
  };

  return (
    <>
      <h1>Tenant app runner</h1>
      <p>
        AI app builders put code nobody reviewed next to everyone else’s. Pick a generated app, deploy it, and see whether
        its neighbor notices.
      </p>

      <section>
        <h2>1. Pick an app someone asked the AI to build</h2>
        <div className="apps">
          {apps.map((a) => (
            <button key={a.id} className={a.id === id ? "on" : ""} disabled={!!working} onClick={() => choose(a.id)}>
              <strong>{a.title}</strong><br /><span className="mute">“{a.prompt}”</span>
            </button>
          ))}
        </div>
        {app && <pre>{app.source}</pre>}
        <p>
          <button className="go" id="deploy" disabled={!!working || !app}
            onClick={() => doing("Reading the code and sizing limits…", async () => {
              const d = await post<Deploy>("/api/deploy", { app: id, useModel });
              setDeploy(d); setRun(undefined);
              if (d.sizing) setLimits(Object.fromEntries(Object.entries(d.sizing.limits).map(([k, v]) => [k, String(v)])));
            })}>
            Deploy
          </button>{" "}
          <label className="mute"><input type="checkbox" checked={useModel} onChange={(e) => setUseModel(e.target.checked)} /> ask the AI model to size it</label>
        </p>
      </section>

      {deploy?.refused && (
        <section className="refused" id="refused">
          <h2>Deploy refused</h2>
          {deploy.findings.map((f, i) => <p key={i}><span className="bad">Line {f.line}:</span> {f.text}.</p>)}
          <p className="mute">The code never ran.</p>
        </section>
      )}

      {deploy && !deploy.refused && (
        <section id="sizing">
          <h2>2. Limits for this app</h2>
          {deploy.findings.length
            ? deploy.findings.map((f, i) => <p key={i}><span className="bad">Line {f.line}:</span> {f.text}.</p>)
            : <p>No risky pattern found.</p>}
          {deploy.sizing?.why && <p>Model: “{deploy.sizing.why}”</p>}
          <p className="mute" id="model-label">{deploy.sizing?.label.replace(/\.$/, "")}. The model can only make the rule limits stricter.</p>
          <div className="limits">
            {(Object.keys(LABELS) as (keyof Limits)[]).map((k) => (
              <label key={k}>{LABELS[k]}
                <input inputMode="numeric" value={limits[k] ?? ""} onChange={(e) => setLimits({ ...limits, [k]: e.target.value })} />
              </label>
            ))}
          </div>
          <button className="go" id="load" disabled={!!working}
            onClick={() => doing("Sending real traffic, limits off then on (about 10 seconds)…", async () => {
              setRun(undefined);
              const r = await post<Run>("/api/run", { app: id, limits });
              setRun(r);
              setLimits(Object.fromEntries(Object.entries(r.limits).map(([k, v]) => [k, String(v)])));
            })}>
            Run the load test
          </button>
        </section>
      )}

      {working && <p role="status">{working}</p>}
      {error && <p className="bad" role="alert">{error}</p>}
      {run && app && <Results run={run} app={app} />}

      {rules && (
        <section>
          <h2>Deploy check, regression set</h2>
          <table>
            <thead><tr><th>Kind of problem</th><th>Snippets caught correctly</th></tr></thead>
            <tbody>{Object.entries(rules).map(([k, v]) => <tr key={k}><td>{k === "none" ? "harmless (must pass)" : k}</td><td>{v.right} of {v.total}</td></tr>)}</tbody>
          </table>
          <p className="mute">Hand-written snippets that guard the rules against regressions. Not a measure of how well they catch unseen code.</p>
        </section>
      )}
      <p className="mute">
        All apps and data are made up. Isolation here is one OS process per tenant; a production platform would use
        containers or microVMs. <a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/tenant-app-runner">Code and technical details</a>
      </p>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<Page />);
