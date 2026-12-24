import type { State, Step } from "./types";
import { agreement, args, predicted } from "./view";

export function Sandbox({ tool, tasks, task, setTask, gated, setGated, state, acting, busy, act }: {
  tool: string; tasks: string[]; task: number; setTask: (n: number) => void; gated: boolean; setGated: (on: boolean) => void;
  state: State; acting: string; busy: boolean; act: (path: string, body: unknown) => void;
}) {
  const run = state.run?.tool === tool ? state.run : null;
  const waiting = state.approvals.filter((a) => a.status === "waiting");
  const done = run ? state.comparison : null;
  return (
    <section id="agent" className="panel sandbox">
      <h3>Try it in the sandbox</h3>
      <p className="muted">The sandbox answers the same Table API calls and runs the exported rule scripts. It is a stand-in, not
        ServiceNow. Its clock says {state.now}.</p>
      <p><strong>{run?.acting.label ?? acting}</strong></p>
      {tasks.length > 1 ? (
        <label>Task
          <select value={task} onChange={(e) => setTask(Number(e.target.value))}>
            {tasks.map((t, i) => <option key={i} value={i}>{t}</option>)}
          </select>
        </label>
      ) : <p>Task: {tasks[0]}</p>}
      {tasks.length > 1 && <p className="phone">{tasks[task]}</p>}
      <div className="row">
        <button disabled={busy} onClick={() => act("/api/sample/run", { tool, task, gated })}>
          {busy ? "Working..." : "Let the agent do it"}
        </button>
        <button className="quiet" disabled={busy} onClick={() => setGated(!gated)}>
          {gated ? "Take the gate away" : "Put the gate in front"}
        </button>
        <span className={gated ? "flag on" : "flag"}>{gated ? "The gate is in front" : "No gate"}</span>
      </div>
      <p className="muted">Each run starts from the sample records.</p>

      {run && (
        <>
          <ol className="steps" aria-live="polite">{run.steps.map((s, i) => <StepRow key={i} step={s} />)}</ol>
          {waiting.map((a) => (
            <div key={a.id} className="approval">
              <p><strong>A person has to decide.</strong> {a.summary}.</p>
              <div className="row">
                <button disabled={busy} onClick={() => act(`/api/sample/approvals/${a.id}`, { approve: true })}>Approve</button>
                <button className="quiet" disabled={busy} onClick={() => act(`/api/sample/approvals/${a.id}`, { approve: false })}>Decline</button>
                {tool === "resolve_incident" && task === 0 &&
                  <button className="quiet" disabled={busy} onClick={() => act("/api/sample/link", {})}>Link one more ticket</button>}
              </div>
            </div>
          ))}
          <p>Status: <strong>{run.status}</strong></p>
        </>
      )}

      {done && (
        <>
          <h3>Predicted and happened</h3>
          {done.rows.length > 0 ? (
            <div className="scroll">
              <table className="numbers">
                <thead><tr><th>Effect</th><th>Predicted</th><th>Happened</th></tr></thead>
                <tbody>{done.rows.map((r) => (
                  <tr key={r.kind}><th scope="row">{r.what}</th><td>{predicted(r)}</td><td>{r.happened}</td></tr>
                ))}</tbody>
              </table>
            </div>
          ) : <p>No effect beyond the record was predicted, and none happened.</p>}
          <p className={agreement(done).ok ? "agree" : "differ"}>{agreement(done).text}
            <small>Predicted in {done.ms} ms with {done.reads} read {done.reads === 1 ? "call" : "calls"}.</small></p>
          {done.unread.map((u, i) => <p key={i} className="differ">Could not read: {u.what}, {u.why}.</p>)}
          {done.errors.map((e, i) => <p key={i} className="differ">Script error in the sandbox: {e.rule} {e.message}</p>)}
          {done.changed.length > 0 && (
            <details><summary>Other records changed: {done.changed.length}</summary>
              <ul>{done.changed.map((c, i) => <li key={i}>{c.label} {c.title} <small>{c.rule}</small></li>)}</ul></details>
          )}
          <details><summary>Outbox: {state.outbox.length}</summary>
            <ul>{state.outbox.map((m) => (
              <li key={m.id}>{m.kind === "rest" ? `Call to ${m.name}` : `To ${m.people.join(", ")}: ${m.subject || m.name}`}
                <small>{m.rule}</small></li>
            ))}</ul></details>
        </>
      )}
    </section>
  );
}

function StepRow({ step }: { step: Step }) {
  if (step.type === "say") return <li className="say"><b>{step.who}</b> {step.text}</li>;
  if (step.type === "call") return <li><b>agent calls</b> <code>{step.tool}({args(step.arguments)})</code></li>;
  const r = step.result!;
  return (
    <li className={r.ok ? "yes" : "no"}>
      <b>{step.who === "instance" ? "sandbox" : step.who} {r.ok ? "accepts" : "refuses"}</b>{" "}
      {r.ok ? (r.unchanged ? "Nothing to change." : "Written.") : <>{r.message}. {r.detail}</>}
      {!!r.fields?.length && (
        <ul>{r.fields.map((f, i) => (
          <li key={i}><strong>{f.label ?? f.input}</strong>{f.rule && `, rule: ${f.rule}`}. Allowed: {[f.allowed].flat().join(", ")}</li>
        ))}</ul>
      )}
    </li>
  );
}
