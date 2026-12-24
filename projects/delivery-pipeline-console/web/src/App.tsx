import { useCallback, useEffect, useState } from "react";
import { call, type Report, type Run, type Runs } from "./api";
import { clock } from "./format";

type Tab = "speed" | "oncall" | "controls";

export function App() {
  const [samples, setSamples] = useState<Record<string, string>>({});
  const [name, setName] = useState("checkout-api");
  const [yaml, setYaml] = useState("");
  const [fixes, setFixes] = useState<string[]>([]);
  const [report, setReport] = useState<Report>();
  const [checkError, setCheckError] = useState("");
  const [tab, setTab] = useState<Tab>("speed");
  const [runs, setRuns] = useState<Runs>({ runs: [], workerUp: true, workerNumber: 1 });
  const [open, setOpen] = useState("");
  const [run, setRun] = useState<Run>();
  const [error, setError] = useState("");

  const analyse = useCallback(async (src: string, chosen: string[]) => {
    try {
      setReport(await call<Report>("/api/check", { yaml: src, fixes: chosen }));
      setCheckError("");
    } catch (e) {
      setReport(undefined);
      setCheckError((e as Error).message);
    }
  }, []);

  useEffect(() => {
    call<Record<string, string>>("/api/pipelines").then((s) => {
      setSamples(s);
      setYaml(s["checkout-api"]);
      void analyse(s["checkout-api"], []);
    }).catch((e: Error) => setError(e.message));
  }, [analyse]);

  const refresh = useCallback(async () => {
    try {
      setRuns(await call<Runs>("/api/runs"));
      setRun(open ? await call<Run>(`/api/runs/${open}`) : undefined);
    } catch {
      /* the next poll retries */
    }
  }, [open]);

  useEffect(() => {
    void refresh();
    const t = setInterval(() => void refresh(), 1000);
    return () => clearInterval(t);
  }, [refresh]);

  const act = async (path: string, body: unknown) => {
    try {
      setError("");
      await call(path, body);
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const pick = (n: string) => {
    setName(n);
    setYaml(samples[n]);
    setFixes([]);
    setError("");
    void analyse(samples[n], []);
  };

  const toggle = (step: string) => {
    const next = fixes.includes(step) ? fixes.filter((f) => f !== step) : [...fixes, step];
    setFixes(next);
    void analyse(yaml, next);
  };

  const start = async (author: string, brk: string) => {
    try {
      setError("");
      const { id } = await call<{ id: string }>("/api/runs", { yaml, fixes, author, break: brk });
      setOpen(id);
      setTab("oncall");
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const blocked = report?.findings.some((f) => f.level === "error") ?? true;

  return (
    <main>
      <header>
        <h1>Delivery pipeline console</h1>
        <p>For the team that runs the pipelines every other engineer ships through: find what makes releases slow,
          get a stuck release moving, and show an auditor who approved what. Argo Workflows templates, run on Temporal.
          All services and names are invented. Steps are simulated: nothing is built or deployed.</p>
      </header>

      <div className="bar">
        <label>Pipeline
          <select aria-label="Pipeline" value={name} onChange={(e) => pick(e.target.value)}>
            {Object.keys(samples).map((n) => <option key={n}>{n}</option>)}
          </select>
        </label>
        <StartForm blocked={blocked} steps={report?.pipeline.steps.filter((s) => !s.gate).map((s) => s.name) ?? []} onStart={start} />
      </div>
      {error && <p className="error" role="alert">{error}</p>}

      <nav>
        {([["speed", "Where the time goes"], ["oncall", "Runs and on-call"], ["controls", "Template and controls"]] as const).map(([k, label]) =>
          <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{label}</button>)}
      </nav>

      {tab === "speed" && report && <Speed report={report} fixes={fixes} toggle={toggle} />}
      {tab === "speed" && !report && <p className="error">{checkError}</p>}
      {tab === "controls" && (
        <section>
          <p>Edit the Argo Workflows template and check it. A run is refused while any error remains.</p>
          <textarea aria-label="Workflow YAML" value={yaml} spellCheck={false} onChange={(e) => setYaml(e.target.value)} />
          <p><button onClick={() => { setFixes([]); void analyse(yaml, []); }}>Check template</button></p>
          {checkError && <p className="error" role="alert">{checkError}</p>}
          {report && (report.findings.length === 0 ? <p className="ok">No findings. This template may run.</p> : (
            <div className="scroll"><table>
              <thead><tr><th>Level</th><th>Step</th><th>Control</th><th>Finding</th></tr></thead>
              <tbody>{report.findings.map((f, i) =>
                <tr key={i}><td className={f.level}>{f.level}</td><td>{f.step}</td><td>{f.control}</td><td>{f.text}</td></tr>)}</tbody>
            </table></div>
          ))}
        </section>
      )}
      {tab === "oncall" && (
        <section>
          <div className="worker">
            <span>Worker {runs.workerNumber}: <b className={runs.workerUp ? "ok" : "error"}>{runs.workerUp ? "up" : "stopped"}</b></span>
            {runs.workerUp
              ? <button onClick={() => act("/api/worker", { action: "stop" })}>Stop the worker</button>
              : <button onClick={() => act("/api/worker", { action: "start" })}>Start a new worker</button>}
          </div>
          {runs.runs.length === 0 ? <p>No runs yet. Press <b>Start run</b> above.</p> : (
            <div className="scroll"><table>
              <thead><tr><th>Run</th><th>Pipeline</th><th>Author</th><th>State</th></tr></thead>
              <tbody>{runs.runs.map((r) =>
                <tr key={r.id} className={r.id === open ? "sel" : ""}>
                  <td><button className="link" onClick={() => { setOpen(r.id); setRun(undefined); }}>{r.id}</button></td>
                  <td>{r.pipeline}</td><td>{r.author}</td><td>{r.status}</td>
                </tr>)}</tbody>
            </table></div>
          )}
          {run && <RunView run={run} act={act} />}
        </section>
      )}
    </main>
  );
}

function StartForm({ blocked, steps, onStart }: { blocked: boolean; steps: string[]; onStart: (a: string, b: string) => void }) {
  const [author, setAuthor] = useState("dana");
  const [brk, setBrk] = useState("");
  return (
    <>
      <label>Change author<input value={author} maxLength={40} onChange={(e) => setAuthor(e.target.value)} /></label>
      <label>Make a step fail
        <select aria-label="Make a step fail" value={brk} onChange={(e) => setBrk(e.target.value)}>
          <option value="">none</option>
          {steps.map((s) => <option key={s}>{s}</option>)}
        </select>
      </label>
      <button className="go" disabled={blocked} title={blocked ? "Fix the template findings first" : ""} onClick={() => onStart(author, brk)}>Start run</button>
    </>
  );
}

function Speed({ report, fixes, toggle }: { report: Report; fixes: string[]; toggle: (s: string) => void }) {
  const { pipeline, path, fixed } = report;
  const critical = new Set(fixed.steps);
  return (
    <section>
      <p>{pipeline.about}</p>
      <div className="cards">
        <div><span>Today</span><b>{clock(path.wall)}</b></div>
        <div><span>With the ticked changes</span><b className={fixed.wall < path.wall ? "ok" : ""}>{clock(fixed.wall)}</b></div>
        <div><span>Critical path</span><em>{fixed.steps.join(" → ")}</em></div>
      </div>
      <h2>What to change first</h2>
      {report.savings.length === 0 ? <p>This template proposes no changes.</p> : (
        <ul className="fixes">{report.savings.map((s) =>
          <li key={s.step}>
            <label><input type="checkbox" checked={fixes.includes(s.step)} onChange={() => toggle(s.step)} /> {s.text}</label>
            <span>{s.saves > 0 ? `saves ${clock(s.saves)}` : "saves nothing: not on the critical path"}</span>
          </li>)}</ul>
      )}
      <h2>Steps</h2>
      <div className="scroll"><table>
        <thead><tr><th>Step</th><th>Waits for</th><th>Time today</th><th>On critical path after changes</th></tr></thead>
        <tbody>{pipeline.steps.map((s) =>
          <tr key={s.name} className={critical.has(s.name) ? "crit" : ""}>
            <td>{s.name}</td><td>{s.deps.join(", ") || "nothing"}</td>
            <td>{s.gate ? "a person" : clock(s.seconds)}</td><td>{critical.has(s.name) && !s.gate ? "yes" : ""}</td>
          </tr>)}</tbody>
      </table></div>
    </section>
  );
}

function RunView({ run, act }: { run: Run; act: (p: string, b: unknown) => Promise<void> }) {
  const [person, setPerson] = useState("lee");
  const [verdict, setVerdict] = useState("");
  const steps = run.state.steps ?? [];
  const events = run.state.events ?? [];
  const total = Math.max(1, run.path.wall, ...steps.map((s) => s.end));
  const critical = new Set(run.path.steps);
  const exported = () => ({ run: run.id, pipeline: run.state.pipeline, author: run.state.author, commit: run.state.commit, events });

  const download = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(exported(), null, 2)], { type: "application/json" }));
    a.download = `${run.id}-evidence.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  };

  const verify = async (tamper: boolean) => {
    const copy = structuredClone(events);
    const target = copy.find((e) => e.type === "approved") ?? copy[0];
    if (tamper) target.actor = run.state.author;
    const r = await call<{ records: number; brokenAt: number }>("/api/verify", { events: copy });
    setVerdict(r.brokenAt === 0
      ? `${r.records} records, chain intact`
      : `chain broken at record ${r.brokenAt}: it was changed after it was written`);
  };

  return (
    <div className="run">
      <h2>{run.id} · {run.state.pipeline} · {run.summary}</h2>
      <p>Commit {run.state.commit} by {run.state.author}.{run.path.wall > 0 && ` Pipeline time ${clock(run.path.wall)}.`}</p>
      <label>Acting as<input value={person} maxLength={40} onChange={(e) => setPerson(e.target.value)} /></label>
      <div className="scroll"><table>
        <thead><tr><th>Step</th><th>State</th><th>Timeline</th><th>Times applied</th><th>Action</th></tr></thead>
        <tbody>{steps.map((s) =>
          <tr key={s.name} className={critical.has(s.name) ? "crit" : ""}>
            <td>{s.name}</td>
            <td><span className={`pill ${s.status}`}>{s.status.replace("-", " ")}</span>{s.error && <div className="error">{s.error}</div>}</td>
            <td><div className="track">{s.status === "passed" && !s.gate &&
              <i style={{ marginLeft: `${(s.start / total) * 100}%`, width: `${((s.end - s.start) / total) * 100}%` }} />}</div></td>
            <td>{s.gate ? "" : run.applied[s.name]}{run.skipped[s.name] > 0 && <div className="warn">delivered again, ignored</div>}</td>
            <td>
              {s.status === "needs-approval" &&
                <button onClick={() => act(`/api/runs/${run.id}/approve`, { step: s.name, actor: person })}>Approve</button>}
              {s.status === "failed" && <>
                <button onClick={() => act(`/api/runs/${run.id}/failed`, { step: s.name, actor: person, action: "retry" })}>Retry this step</button>{" "}
                <button onClick={() => act(`/api/runs/${run.id}/failed`, { step: s.name, actor: person, action: "abandon" })}>Abandon</button>
              </>}
            </td>
          </tr>)}</tbody>
      </table></div>
      <h2>Change evidence</h2>
      <p>
        <button onClick={download}>Download evidence</button>{" "}
        <button onClick={() => void verify(false)}>Verify chain</button>{" "}
        <button onClick={() => void verify(true)}>Verify an edited copy</button>
      </p>
      {verdict && <p role="status"><b>{verdict}</b></p>}
      <div className="scroll"><table>
        <thead><tr><th>#</th><th>Time (UTC)</th><th>Event</th><th>Step</th><th>Who</th><th>Detail</th><th>Hash</th></tr></thead>
        <tbody>{events.map((e) =>
          <tr key={e.seq}><td>{e.seq}</td><td>{e.at.slice(11, 19)}</td><td>{e.type}</td><td>{e.step}</td><td>{e.actor}</td><td>{e.detail}</td><td><code>{e.hash.slice(0, 10)}</code></td></tr>)}</tbody>
      </table></div>
    </div>
  );
}
