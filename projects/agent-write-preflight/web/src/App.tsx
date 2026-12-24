import { useEffect, useRef, useState } from "react";
import { call, useSandbox } from "./api";
import { Detail } from "./Detail";
import { Sandbox } from "./Sandbox";
import type { Info, Report, State } from "./types";
import { ignoredLine, measuredLine, missing, save, skippedCell, tone, TOUR, unreadCell } from "./view";

type Sample = { report: Report; state: State; tasks: Record<string, string[]> };

export function App() {
  const [info, setInfo] = useState<Info | null>(null);
  const [sample, setSample] = useState<Sample | null>(null);
  const [own, setOwn] = useState<Report | null>(null);
  const [showOwn, setShowOwn] = useState(false);
  const [open, setOpen] = useState("");
  const [gated, setGated] = useState(false);
  const [task, setTask] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [tour, setTour] = useState(-1);
  const files = useRef<{ form: FormData; scripts: Record<string, string> } | null>(null);
  const report = showOwn ? own : sample?.report;
  const tool = report?.tools.find((t) => t.name === open);

  useEffect(() => { call<Info>("/api/info").then(setInfo).catch((e) => setError(e.message)); }, []);

  async function run<T>(work: () => Promise<T>): Promise<T | undefined> {
    setBusy(true);
    setError("");
    try {
      return await work();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const checkSample = () => run(async () => {
    const found = await call<Sample>("/api/sample/check", {});
    useSandbox(found.state.sandbox);
    setSample(found);
    setShowOwn(false);
    return found;
  });

  const reset = () => run(async () => {
    const found = await call<Sample>("/api/sample/reset", {});
    useSandbox(found.state.sandbox);
    setSample((old) => (old ? { ...old, ...found } : null));
    setGated(false);
    setTask(0);
  });

  const act = (path: string, body: unknown) => run(async () => {
    const state = await call<State>(path, body);
    setSample((old) => old && { ...old, state });
  });

  const addScript = (name: string, script: string) => run(async () => {
    if (showOwn && files.current) {
      files.current.scripts[name] = script;
      files.current.form.set("scripts", JSON.stringify(files.current.scripts));
      setOwn((await call<{ report: Report }>("/api/check", files.current.form)).report);
      return;
    }
    const found = await call<{ report: Report; state: State }>("/api/sample/script", { name, script });
    setSample((old) => old && { ...old, ...found });
  });

  const checkOwn = (form: FormData) => run(async () => {
    files.current = { form, scripts: {} };
    setOwn((await call<{ report: Report }>("/api/check", form)).report);
    setOpen("");
    setTimeout(() => document.getElementById("report")?.scrollIntoView({ behavior: "smooth" }), 50);
  });

  function pick(name: string) {
    setOpen(name === open ? "" : name);
    setTask(0);
    setGated(false);
    if (name !== open) setTimeout(() => document.getElementById("detail")?.scrollIntoView({ behavior: "smooth" }), 50);
  }

  async function go(n: number) {
    setTour(n);
    const step = TOUR[n];
    if (!step) return;
    if (step.target === "own") setShowOwn(true);
    else if (n > 0) {
      setShowOwn(false);
      if (!sample) await checkSample();
    }
    if (step.tool) {
      setOpen(step.tool);
      setTask(0);
      setGated(false);
    }
    setTimeout(() => document.getElementById(step.target)?.scrollIntoView({ behavior: "smooth", block: "start" }), 80);
  }

  return (
    <main className={tour >= 0 ? `touring at-${TOUR[tour].target}` : ""}>
      <header>
        <p className="name">agent-write-preflight</p>
        <h1>Your agent may write to ServiceNow. Which of your own rules will it skip?</h1>
        <p className="lead">For platform owners and architects. People fill in a form. An agent uses the API. This reads your
          exported rules and shows the difference, before the agent goes live.</p>
        <div className="row" id="check">
          <button className="main" disabled={busy} onClick={checkSample}>Check the sample agent</button>
          <button className="quiet" onClick={() => setShowOwn(true)}>Use your own export</button>
          <button className="quiet" onClick={() => go(0)}>3-minute tour</button>
          {sample && <button className="quiet" disabled={busy} onClick={reset}>Reset sample data</button>}
        </div>
      </header>
      {error && <p role="alert">{error}</p>}

      {showOwn && <Own info={info} busy={busy} onCheck={checkOwn} />}

      {report && (
        <section id="report">
          <p className="headline">{report.headline}</p>
          <p className="muted">Only the rules in the export are checked. A rule that was never put into it is not seen.</p>
          {(report.unread.length > 0 || report.tools.some((t) => t.unread.length)) && (
            <div className="panel lost"><h3>Could not read</h3>
              <ul>
                {report.tools.flatMap((t) => t.unread.map((u, i) => (
                  <li key={t.name + i}><strong>{t.name}</strong>: {u.what}, {u.why}</li>)))}
                {report.unread.map((u, i) => <li key={i}>In the export: {u.what}, {u.why}</li>)}
              </ul></div>
          )}
          <div className="scroll">
            <table className="tools">
              <thead><tr><th>Tool</th><th>Rules skipped</th><th>Also sets off</th><th>Could not read</th><th>Verdict</th></tr></thead>
              <tbody>
                {report.tools.map((t) => (
                  <tr key={t.name} className={t.name === open ? "open" : ""}>
                    <th scope="row"><button className="link" aria-expanded={t.name === open} onClick={() => pick(t.name)}>{t.name}</button></th>
                    <td data-label="Rules skipped" className={t.skipped.length ? "warn" : "muted"}>{skippedCell(t)}</td>
                    <td data-label="Also sets off" className={t.sets_off.length ? "" : "muted"}>{t.sets_off.join("; ") || "nothing"}</td>
                    <td data-label="Could not read" className={t.unread.length ? "warn" : "muted"}>{unreadCell(t)}</td>
                    <td className="outcome"><span className={`verdict ${tone(t.verdict)}`}>{t.verdict}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted">{measuredLine(report.measured)} Press a tool name for the evidence.</p>
          {report.ignored.length > 0 && <p className="muted">In the export but not read: {ignoredLine(report.ignored)}.</p>}

          {tool && (
            <article>
              <Detail key={`${showOwn}${tool.name}`} tool={tool} busy={busy} onScript={addScript}
                policies={report.files.data_policies.filter((p) => p.tools.includes(tool.name))}
                sampleScript={!showOwn && missing(report).includes("ServerLifecycle") ? () =>
                  fetch("/api/sample/files/ServerLifecycle.js").then((r) => r.text()) : undefined}>
              {!showOwn && sample && (
                <Sandbox tool={tool.name} tasks={sample.tasks[tool.name] ?? []} task={task} setTask={setTask} gated={gated}
                  setGated={setGated} state={sample.state} acting={info?.acting.label ?? ""} busy={busy} act={act} />
              )}
              </Detail>
            </article>
          )}

          <section className="panel">
            <h3>Open to the account, needed by no tool</h3>
            {!report.roles.length ? <p>Name the roles of the agent account to see this.</p> : !report.access.length
              ? <p>Nothing found in the exported access rules for {report.roles.join(", ")}.</p>
              : <ul>{report.access.map((a, i) => (
                <li key={i}>{a.operation} {a.table}{a.field && `.${a.field}`} <small>through {a.through.join(", ")}
                  {a.scripted && ". The rule also has a condition or script that was not read"}</small></li>
              ))}</ul>}
          </section>
          <section className="panel">
            <h3>Take the files with you</h3>
            <div className="row">
              <button className="quiet" onClick={() => save("tools.json", report.files.tools)}>Stricter tools</button>
              <button className="quiet" onClick={() => save("gate.json", report.files.gate)}>Gate file</button>
              <button className="quiet" onClick={() => save("data-policies.json", report.files.data_policies)}>Data policies</button>
              <button className="quiet" onClick={() => save("report.json", report)}>Whole report</button>
            </div>
          </section>
          {!showOwn && sample && (
            <section className="panel">
              <h3>Connect your own Claude client</h3>
              <p>This address leads to your copy of the sample, behind the gate. It cannot approve anything.</p>
              <pre>claude mcp add --transport http preflight "{location.origin}{sample.state.mcp}"</pre>
              <button className="quiet" onClick={() => run(async () => {
                const state = await call<State>("/api/sample/state");
                setSample((old) => old && { ...old, state });
              })}>Show what it did</button>
              <ul>{sample.state.approvals.filter((a) => a.status === "waiting" && !sample.state.run).map((a) => (
                <li key={a.id}>{a.tool}: {a.summary}. <button className="quiet" disabled={busy}
                  onClick={() => act(`/api/sample/approvals/${a.id}`, { approve: true })}>Approve</button></li>
              ))}</ul>
            </section>
          )}
        </section>
      )}

      {!report && (
        <section className="panel">
          <h3>For each tool that writes, the report says</h3>
          <ul>
            <li>what could not be read, first, because unknown is never safe</li>
            <li>which rules people must follow on the form and the agent skips</li>
            <li>what else the write sets off: other records, e-mails, calls to other systems</li>
            <li>what the account behind the agent may do that no tool needs</li>
          </ul>
          <p>Then it writes the repair: a stricter tool, a gate file, and the data policies to add.</p>
        </section>
      )}

      {info && (
        <details className="panel">
          <summary>What this reads, and what it ignores</summary>
          <div className="columns">
            <div><h3>Reads</h3><p>{info.reads.records.join(", ")}.</p>
              <h3>Follows in scripts</h3><ul>{info.reads.scripts.map((s) => <li key={s}>{s}</li>)}</ul>
              <h3>Query operators</h3><p>{info.reads.operators.join(", ")}, with ^, ^OR and ^NQ.</p></div>
            <div><h3>Ignores: read these by hand</h3><ul>{info.reads.ignores.map((s) => <li key={s}>{s}</li>)}</ul></div>
          </div>
        </details>
      )}
      <footer>The sample company and its records are invented. This page never calls an instance. ServiceNow and Claude are products
        this tool works with. It is not made or endorsed by their owners.</footer>

      {tour >= 0 && (
        <aside className="tour" aria-label="Tour">
          <p><strong>{tour + 1} of {TOUR.length}: {TOUR[tour].title}</strong></p>
          <p>{TOUR[tour].text}</p>
          <div className="row">
            {tour > 0 && <button className="quiet" onClick={() => go(tour - 1)}>Back</button>}
            {tour < TOUR.length - 1 && <button disabled={busy} onClick={() => go(tour + 1)}>Next</button>}
            <button className="quiet" onClick={() => setTour(-1)}>{tour < TOUR.length - 1 ? "Leave the tour" : "Finish"}</button>
          </div>
        </aside>
      )}
    </main>
  );
}

function Own({ info, busy, onCheck }: { info: Info | null; busy: boolean; onCheck: (form: FormData) => void }) {
  return (
    <form id="own" className="panel" onSubmit={(e) => { e.preventDefault(); onCheck(new FormData(e.currentTarget)); }}>
      <h2>Use your own export</h2>
      <p>An update set holds only what was captured into it. Put the rules of the tables your tools write to in it, or add them
        from a list export to XML. A table with no rule in the file is rated "do not connect".</p>
      <p>Your files are read in memory and not kept. To see the shape first:{" "}
        <a href="/api/sample/files/update-set.xml" download>sample update set</a>,{" "}
        <a href="/api/sample/files/tools.json" download>sample tool list</a>.</p>
      <label>Update set XML (up to {info?.limits.update_set_mb ?? 5} MB)
        <input type="file" name="update_set" accept=".xml" required /></label>
      <label>Tool list JSON, from MCP tools/list or Claude tool definitions (up to {info?.limits.tools_mb ?? 1} MB)
        <input type="file" name="tool_list" accept=".json" required /></label>
      <label>Roles of the agent account, with commas
        <input type="text" name="roles" placeholder="itil" /></label>
      <button disabled={busy}>{busy ? "Working..." : "Check my files"}</button>
    </form>
  );
}
