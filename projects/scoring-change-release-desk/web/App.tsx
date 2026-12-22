import { useEffect, useState } from "react";
import type { View } from "../src/desk";
import { call } from "./api";
import { Preview } from "./Preview";

export function App() {
  const [view, setView] = useState<View>();
  const [selected, setSelected] = useState("partial-credit");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");

  const run = (path: string, body?: unknown) =>
    call<View>(path, body).then(
      (v) => {
        setView(v);
        setError("");
      },
      (e: Error) => setError(e.message),
    );
  useEffect(() => void run("/api/state"), []);
  if (!view) return <main>{error || "Loading…"}</main>;

  const change = view.changes.find((c) => c.id === selected)!;
  const failed = change.checks.filter((c) => !c.pass).length;
  const post = (action: string, body: unknown = {}) => run(`/api/changes/${change.id}/${action}`, body);

  return (
    <main>
      <header>
        <div>
          <h1>Scoring change release desk</h1>
          <p>
            A coding agent proposed a change to how homework is scored. See whose grade moves before any student does.
            Grade 9 Biology, {view.students} invented students.
          </p>
        </div>
        <button onClick={() => (setNote(""), run("/api/reset", {}))}>Reset demo</button>
      </header>

      <nav aria-label="Proposed changes">
        {view.changes.map((c) => (
          <button key={c.id} aria-pressed={c.id === selected} onClick={() => (setSelected(c.id), setNote(""), setError(""))}>
            <strong>{c.title}</strong>
            <span className={c.checks.every((x) => x.pass) ? "ok" : "bad"}>
              {c.checks.every((x) => x.pass) ? (c.stage ? view.stages[c.stage] : c.approved ? "Approved, not released" : "Ready for review") : "Checks failing"}
            </span>
          </button>
        ))}
      </nav>

      <section className="cols">
        <div>
          <h2>The request</h2>
          <p>{change.request}</p>
          <p className="muted">Agent's summary: “{change.agentSummary}”</p>
          <h2>
            Checks {failed ? <span className="bad">{failed} failing</span> : <span className="ok">all pass</span>}
          </h2>
          <ul className="checks">
            {change.checks.map((c) => (
              <li key={c.name} className={c.pass ? "pass" : "fail"}>
                <b>{c.pass ? "Pass" : "Fail"}</b> {c.name}
                {!c.pass && <small>{c.detail}</small>}
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h2>Whose score moves (out of 8 points)</h2>
          <table>
            <thead>
              <tr>
                <th scope="col">Section</th>
                <th scope="col">Students changed</th>
                <th scope="col">Examples: old → new</th>
                <th scope="col">Rule in use</th>
              </tr>
            </thead>
            <tbody>
              {change.impact.map((s) => (
                <tr key={s.section}>
                  <th scope="row">{s.section}</th>
                  <td>
                    {s.changed} of {s.students}
                  </td>
                  <td>{s.examples.slice(0, 2).map((e) => `${e.student.split(" ")[1]} ${e.before} → ${e.after}`).join(", ")}</td>
                  <td>{s.live ? <b className="ok">New</b> : "Old"}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <h2>Engineer review and release</h2>
          {!change.approved ? (
            <>
              <label htmlFor="note">What did you check?</label>
              <textarea id="note" rows={2} value={note} onChange={(e) => setNote(e.target.value)} />
              <button className="primary" onClick={() => post("approve", { note })}>
                Approve change
              </button>
            </>
          ) : (
            <>
              <ol className="stages">
                {view.stages.slice(1).map((name, i) => (
                  <li key={name} className={change.stage > i ? "done" : ""}>
                    {name}
                  </li>
                ))}
              </ol>
              <button className="primary" disabled={change.stage === view.stages.length - 1} onClick={() => post("advance")}>
                Release to next stage
              </button>
              <button onClick={() => post("rollback")}>Roll back</button>
            </>
          )}
          <p role="alert" className="bad">
            {error}
          </p>
          {view.log.length > 0 && (
            <ul className="log">
              {view.log.slice(0, 5).map((line, i) => (
                <li key={view.log.length - i}>{line}</li>
              ))}
            </ul>
          )}
        </div>
      </section>

      <Preview key={change.id} changeId={change.id} items={view.items} touches={change.touches} />

      <section className="cols">
        <div>
          <h2>Scoring rule today</h2>
          <pre>{view.currentCode}</pre>
        </div>
        <div>
          <h2>Proposed by the agent</h2>
          <pre>{change.code}</pre>
        </div>
      </section>
    </main>
  );
}
