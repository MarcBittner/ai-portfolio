import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { Deploy, Run } from "../api.js";
import { LABELS, type Limits } from "../limits.js";
import type { ShopLive, TenantStats } from "../load.js";
import type { Live } from "../queue.js";
import { noisySummary, verdict } from "../verdict.js";

interface App { id: string; title: string; prompt: string; traffic: number; source: string; note?: string }
interface State { app?: string; deploy?: Deploy; run?: Run; job?: string }
interface Progress { state: "waiting" | "running" | "done" | "failed"; ahead?: number; live?: Live; result?: Run; error?: string }

const PROBLEMS: Record<string, string> = {
  forbidden: "Tries to leave its sandbox", memory: "Keeps growing in memory", cpu: "Can freeze on one request",
  traffic: "Heavy work on every request", none: "Harmless (must pass)",
};

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error ?? `HTTP ${res.status}`);
  return data as T;
}

const texts = (limits: Limits) => Object.fromEntries(Object.entries(limits).map(([k, v]) => [k, String(v)]));

/** Asks for the run's progress until it ends. One lost answer, common on a phone, does not end the wait. */
async function follow(id: string, onProgress: (p: Progress) => void): Promise<Run> {
  for (let misses = 0; ; ) {
    const res = await fetch(`/api/run/${id}`).catch(() => undefined);
    const p = (await res?.json().catch(() => undefined)) as Progress | undefined;
    if (p?.error) throw new Error(p.error);
    if (p?.state === "failed") throw new Error('The load test broke off. Press "Run the load test" again.');
    if (p?.state === "done") return p.result!;
    if (p) { misses = 0; onProgress(p); }
    else if (++misses > 10) throw new Error("The server does not answer. Check your connection and reload the page.");
    await new Promise((r) => setTimeout(r, 500));
  }
}

function Shop({ live }: { live: Live }) {
  const rows: [string, ShopLive | undefined][] = [["Limits off", live.off], ["Limits on", live.on]];
  return (
    <>
      {rows.map(([name, s]) => (
        <div className="shop" key={name}>
          <span>{name}: {s ? `shop served ${s.served}, failed ${s.failed} of ${s.total}` : "next"}</span>
          <div className="bar" aria-hidden="true">
            {s && <><i className="served" style={{ width: `${(s.served / s.total) * 100}%` }} /><i className="failed" style={{ width: `${(s.failed / s.total) * 100}%` }} /></>}
          </div>
        </div>
      ))}
    </>
  );
}

const counts = (s: TenantStats): ShopLive => ({ served: s.outcomes.ok ?? 0, failed: s.sent - (s.outcomes.ok ?? 0), total: s.sent });

function Results({ run, app }: { run: Run; app: App }) {
  const tone = (s: TenantStats) => (s.okPct >= 99 && s.p95 < 250 ? "good" : "bad");
  const rows: [string, Run["off"]][] = [["Limits off (one shared process)", run.off], ["Limits on (one process per tenant)", run.on]];
  return (
    <section id="results">
      <h2>3. What the neighbor felt</h2>
      <p className="verdict">{verdict(run.off.neighbor, run.on.neighbor)}</p>
      <Shop live={{ off: counts(run.off.neighbor), on: counts(run.on.neighbor) }} />
      <p className="mute">
        A well-behaved shop on the same host got 20 requests a second while “{app.title}” got {app.traffic} a second, for 4
        seconds each way. Measured on this server when the button was pressed.
      </p>
      <div className="scroll">
        <table>
          <thead><tr><th></th><th>Shop requests served</th><th>Shop slowest 5% (p95)</th><th>Noisy app requests served</th><th>What happened to the noisy app</th></tr></thead>
          <tbody>
            {rows.map(([name, r]) => (
              <tr key={name}>
                <td>{name}</td>
                <td className={tone(r.neighbor)}>{r.neighbor.okPct}%</td>
                <td className={tone(r.neighbor)}>{r.neighbor.p95} ms</td>
                <td>{r.noisy.outcomes.ok ?? 0} of {r.noisy.sent}</td>
                <td>{noisySummary(r.noisy)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {run.clamped.map((c) => <p key={c} className="bad">{c}</p>)}
      {app.note && <p>{app.note}</p>}
    </section>
  );
}

const ASKING = "Reading the code, then asking the AI model for limits. The first answer can take half a minute…";
const TESTING = "Sending real traffic, limits off then on (about 10 seconds)…";

function Page() {
  const [apps, setApps] = useState<App[]>([]);
  const [id, setId] = useState("report-export");
  const [deploy, setDeploy] = useState<Deploy>();
  const [limits, setLimits] = useState<Record<string, string>>({});
  const [run, setRun] = useState<Run>();
  const [working, setWorking] = useState("");
  const [progress, setProgress] = useState<Progress>();
  const [error, setError] = useState("");
  const [useModel, setUseModel] = useState(true);
  const [rules, setRules] = useState<Record<string, { right: number; total: number }>>();

  useEffect(() => {
    void Promise.all([
      fetch("/api/apps").then((r) => r.json()),
      fetch("/api/state").then((r) => r.json()).catch(() => ({})),
    ]).then(([d, saved]: [{ apps: App[] }, State]) => {
      setApps(d.apps);
      if (!saved.deploy) return;
      setId(saved.deploy.app);
      setDeploy(saved.deploy);
      setRun(saved.run);
      const known = saved.run?.limits ?? saved.deploy.sizing?.limits;
      if (known) setLimits(texts(known));
      if (saved.job) void doing(TESTING, () => watch(saved.job!));
    });
    fetch("/api/eval").then((r) => r.json()).then(setRules);
  }, []);

  const app = apps.find((a) => a.id === id);
  const choose = (next: string) => { setId(next); setDeploy(undefined); setRun(undefined); setError(""); };
  const doing = async (label: string, job: () => Promise<void>) => {
    setWorking(label); setError("");
    try { await job(); } catch (e) { setError((e as Error).message); }
    setWorking(""); setProgress(undefined);
  };
  const watch = async (job: string) => {
    const r = await follow(job, setProgress);
    setRun(r);
    setLimits(texts(r.limits));
  };

  return (
    <>
      <h1>Tenant app runner</h1>
      <p>
        AI app builders put code nobody reviewed next to everyone else’s. Pick a generated app, deploy it, and see whether
        its neighbor notices.
      </p>
      <p className="start"><strong>Start here:</strong> press “Deploy”, then “Run the load test”. You will see how many of the shop’s customers one bad app hurts, with and without limits.</p>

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
            onClick={() => doing(useModel ? ASKING : "Reading the code…", async () => {
              const d = await post<Deploy>("/api/deploy", { app: id, useModel });
              setDeploy(d); setRun(undefined);
              if (d.sizing) setLimits(texts(d.sizing.limits));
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
          <p className="mute" id="model-label">{deploy.sizing?.label}</p>
          {deploy.sizing?.notes.map((n) => <p key={n}>{n}</p>)}
          <div className="limits">
            {(Object.keys(LABELS) as (keyof Limits)[]).map((k) => (
              <label key={k}>{LABELS[k]}
                <input inputMode="numeric" value={limits[k] ?? ""} onChange={(e) => setLimits({ ...limits, [k]: e.target.value })} />
              </label>
            ))}
          </div>
          <button className="go" id="load" disabled={!!working}
            onClick={() => doing(TESTING, async () => {
              setRun(undefined);
              await watch((await post<{ id: string }>("/api/run", { app: id, limits })).id);
            })}>
            Run the load test
          </button>
        </section>
      )}

      {working && (
        <section id="progress">
          <p role="status">
            {progress?.state === "waiting"
              ? `Waiting for another run. ${progress.ahead} ahead of you, about 10 seconds each. Yours starts by itself.`
              : working}
          </p>
          {progress?.state === "running" && <Shop live={progress.live ?? {}} />}
        </section>
      )}
      {error && <p className="bad" role="alert">{error}</p>}
      {run && app && <Results run={run} app={app} />}

      {rules && (
        <details>
          <summary>How the deploy check is tested</summary>
          <p>Before an app runs, the deploy check reads its code for known problems. These hand-written snippets make sure the check still works.</p>
          <div className="scroll">
            <table>
              <thead><tr><th>Kind of problem</th><th>Snippets judged correctly</th></tr></thead>
              <tbody>{Object.entries(rules).map(([k, v]) => <tr key={k}><td>{PROBLEMS[k] ?? k}</td><td>{v.right} of {v.total}</td></tr>)}</tbody>
            </table>
          </div>
          <p className="mute">This does not measure how well the check catches code it has not seen.</p>
        </details>
      )}
      <p>
        <button id="reset" disabled={!!working} onClick={() => doing("Clearing your results…", async () => {
          await post("/api/reset", {});
          choose("report-export"); setLimits({}); setUseModel(true);
        })}>
          Reset sample data
        </button>
      </p>
      <p className="mute">
        All apps and data are made up. Isolation here is one OS process per tenant; a production platform would use
        containers or microVMs. <a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/tenant-app-runner">Code and technical details</a>
      </p>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<Page />);
