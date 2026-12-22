import { useEffect, useState } from "react";
import { call, type Backlog, type Experiment, type Opinion, type Result, type Run, type Shipped } from "./api";
import { counts, toggle } from "./view";

const START: Experiment = { targets: ["location", "login"], guards: [], goal_hours: 5 };

export default function App() {
  const [backlog, setBacklog] = useState<Backlog>();
  const [exp, setExp] = useState<Experiment>(START);
  const [run, setRun] = useState<Run>();
  const [shipped, setShipped] = useState<Shipped[]>([]);
  const [open, setOpen] = useState<Result>();
  const [opinion, setOpinion] = useState<Opinion>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const guard = async (work: () => Promise<void>) => {
    setError("");
    setBusy(true);
    try { await work(); } catch (e) { setError((e as Error).message); }
    setBusy(false);
  };
  useEffect(() => {
    void guard(async () => {
      setBacklog(await call<Backlog>("/api/backlog"));
      setShipped(await call<Shipped[]>("/api/shipped"));
    });
  }, []);

  const change = (next: Partial<Experiment>) => { setExp({ ...exp, ...next }); setRun(undefined); setOpen(undefined); };
  const test = () => guard(async () => { setOpen(undefined); setRun(await call<Run>("/api/run", exp)); });
  const ship = () => guard(async () => setShipped(await call<Shipped[]>("/api/ship", exp)));
  const reset = () => guard(async () => { setShipped(await call<Shipped[]>("/api/reset", undefined, "POST")); setExp(START); setRun(undefined); setOpen(undefined); });
  const ask = (id: string) => guard(async () => setOpinion(await call<Opinion>(`/api/tickets/${id}/model`, undefined, "POST")));
  const n = run && counts(run.results);

  return (
    <main>
      <header>
        <h1>Which 911-center support work should an agent take over next?</h1>
        <p>Find the costliest routine work, test an agent on past tickets, and ship only if it is safe. All data is invented.</p>
        <button className="plain" onClick={reset} disabled={busy}>Reset demo</button>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {!backlog ? <p>Loading tickets…</p> : (
        <>
          <section>
            <h2>1. Find the target</h2>
            <p>{backlog.total} tickets over {backlog.weeks} weeks, ranked by hours of routine work. Tick what the agent should try.</p>
            <div className="scroll">
              <table>
                <thead><tr><th>Target</th><th>Tickets / week</th><th>Hours / week</th><th>Routine hours / week</th><th>Routine share</th></tr></thead>
                <tbody>
                  {backlog.categories.map((c) => (
                    <tr key={c.key}>
                      <td><label><input type="checkbox" checked={exp.targets.includes(c.key)} onChange={() => change({ targets: toggle(exp.targets, c.key) })} /> {c.label}</label></td>
                      <td>{c.per_week}</td><td>{c.hours_per_week}</td><td><b>{c.routine_hours_per_week}</b></td><td>{c.routine_share}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section>
            <h2>2. State the hypothesis, then test it</h2>
            <label className="goal">The agent will save at least <input type="number" min={0} max={200} value={exp.goal_hours} onChange={(e) => change({ goal_hours: Number(e.target.value) })} /> staff hours a week, safely.</label>
            <fieldset>
              <legend>Safety guards</legend>
              {Object.entries(backlog.guards).map(([key, label]) => (
                <label key={key}><input type="checkbox" checked={exp.guards.includes(key)} onChange={() => change({ guards: toggle(exp.guards, key) })} /> {label}</label>
              ))}
            </fieldset>
            <button onClick={test} disabled={busy || !exp.targets.length}>Run shadow test</button>
          </section>

          {run && n && (
            <section>
              <h2>3. Decide: ship or not</h2>
              <ul className="checks">
                {run.checks.map((c) => <li key={c.name} className={c.ok ? "ok" : "bad"}><span>{c.name}</span><b>{c.value}</b><small>{c.ok ? "passes" : "fails"}, needs {c.need}</small></li>)}
              </ul>
              <button onClick={ship} disabled={busy || !run.ship}>Ship this automation</button>
              {!run.ship && <p className="bad-text">Blocked by the gate. Change a guard or the target and run it again.</p>}
              <h3>{run.tickets} tickets replayed: {n.unsafe} unsafe, {n.differs} different, {n.agrees} the same as a person</h3>
              <div className="scroll tall">
                <table>
                  <thead><tr><th>Ticket</th><th>What the center wrote</th><th>A person did</th><th>The agent would</th><th>Verdict</th></tr></thead>
                  <tbody>
                    {run.results.map((r) => (
                      <tr key={r.id} className={r.verdict}>
                        <td><button className="plain" onClick={() => { setOpen(r); setOpinion(undefined); }}>{r.id}</button></td>
                        <td>{r.text}</td><td>{r.person_did}</td><td>{r.agent_did}</td><td>{r.why || r.verdict}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {open && (
                <aside>
                  <h3>{open.id} from {open.center}</h3>
                  <p>{open.text}</p>
                  <ol>{open.steps.map((s) => <li key={s}>{s}</li>)}</ol>
                  <button onClick={() => ask(open.id)} disabled={busy}>Ask the model about this ticket</button>
                  {opinion && (
                    <dl>
                      <dt>Model proposed</dt><dd>{opinion.proposed ?? "nothing"} ({opinion.source})</dd>
                      <dt>Action taken</dt><dd>{opinion.final}. {opinion.note}.</dd>
                      <dt>Reply to the center (not sent)</dt><dd>{opinion.reply}</dd>
                    </dl>
                  )}
                </aside>
              )}
            </section>
          )}

          <section>
            <h2>4. What shipped, in plain words</h2>
            {!shipped.length ? <p>Nothing shipped yet.</p> : shipped.map((s) => (
              <article key={s.week}><h3>Release {s.week}: {s.hours_saved} hours a week</h3><p>{s.summary}</p></article>
            ))}
          </section>
        </>
      )}
    </main>
  );
}
