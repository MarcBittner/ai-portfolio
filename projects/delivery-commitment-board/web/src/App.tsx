import { useEffect, useState } from "react";
import { call } from "./api";
import { Detail } from "./Detail";
import { Board, worstFirst } from "./logic";

export function App() {
  const [board, setBoard] = useState<Board | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [source, setSource] = useState("Applications");
  const [target, setTarget] = useState("Clinical Integrations");
  const [goals, setGoals] = useState<Record<number, string>>({});
  const [error, setError] = useState("");

  const run = (path: string, body?: unknown, method?: string) =>
    call<Board>(path, body, method).then((b) => { setBoard(b); setError(""); }).catch((e: Error) => setError(e.message));

  useEffect(() => { run("/api/board"); }, []);
  const current = board?.commitments.find((c) => c.id === selected);

  return (
    <main>
      <header>
        <div>
          <h1>Delivery commitment board</h1>
          <p>What the engineering teams of a patient texting platform promised this quarter, and which promises will slip.</p>
        </div>
        <button className="quiet" onClick={() => { setSelected(null); setGoals({}); run("/api/reset", undefined, "POST"); }}>Reset sample data</button>
      </header>
      {error && <p role="alert">{error}</p>}
      {!board ? <p>Loading the quarter…</p> : (
        <>
          <p className="week">Week {board.now} of {board.quarter_weeks}. Forecasts come from each team's queue and what it waits on.</p>
          <section className="totals">
            <div><strong>{board.totals.will_miss}</strong>will miss</div>
            <div><strong>{board.totals.at_risk}</strong>at risk</div>
            <div><strong>{board.totals.unowned}</strong>{board.totals.unowned === 1 ? "system" : "systems"} with no owner</div>
            <div><strong>{board.totals.no_goal}</strong>{board.totals.no_goal === 1 ? "person" : "people"} with no growth goal</div>
          </section>

          <section className="panel">
            <h2>Try a staffing change</h2>
            <p className="teams">{board.teams.map((t) => <span key={t.name}>{t.name}: <b>{t.engineers}</b></span>)}</p>
            <div className="row">
              <label>Move 1 engineer from <select value={source} onChange={(e) => setSource(e.target.value)}>
                {board.teams.map((t) => <option key={t.name}>{t.name}</option>)}
              </select></label>
              <label>to <select value={target} onChange={(e) => setTarget(e.target.value)}>
                {board.teams.map((t) => <option key={t.name}>{t.name}</option>)}
              </select></label>
              <button onClick={() => run("/api/staffing/move", { source, target })}>Move engineer</button>
            </div>
          </section>

          <section className="panel">
            <h2>Commitments</h2>
            <div className="scroll">
              <table>
                <thead><tr><th>Commitment</th><th>Team</th><th>Promised</th><th>Forecast</th><th>Status</th><th>Why</th></tr></thead>
                <tbody>
                  {worstFirst(board.commitments).map((c) => (
                    <tr key={c.id} className={c.id === selected ? "selected" : ""}>
                      <td><button className="link" onClick={() => setSelected(c.id)}>{c.title}</button></td>
                      <td>{c.team}</td>
                      <td>week {c.due_week}{c.original_due !== null && <small> (was {c.original_due})</small>}</td>
                      <td>week {c.week}</td>
                      <td><span className={`badge ${c.status.replace(" ", "-")}`}>{c.status}</span></td>
                      <td>{c.cause}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {current && <Detail key={`${current.id}-${current.due_week}-${current.week}`} item={current} onBoard={(b) => setBoard(b)} />}

          <section className="panel">
            <h2>Systems and owners</h2>
            <div className="scroll">
              <table>
                <thead><tr><th>System</th><th>Team</th><th>Owner</th><th>Documents last reviewed</th></tr></thead>
                <tbody>
                  {board.systems.map((s) => (
                    <tr key={s.id}>
                      <td>{s.name}</td><td>{s.team}</td>
                      <td>
                        <select aria-label={`Owner of ${s.name}`} className={s.owner_id ? "" : "missing"} value={s.owner_id ?? ""}
                          onChange={(e) => run(`/api/systems/${s.id}/owner`, { person_id: Number(e.target.value) })}>
                          <option value="" disabled>No owner</option>
                          {board.people.filter((p) => p.team === s.team).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                        </select>
                      </td>
                      <td>{s.docs_age_days} days ago {s.stale && <span className="badge At-risk">out of date</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="panel">
            <h2>Growth goals</h2>
            <div className="scroll">
              <table>
                <thead><tr><th>Person</th><th>Role and team</th><th>Goal this quarter</th></tr></thead>
                <tbody>
                  {board.people.map((p) => (
                    <tr key={p.id}>
                      <td>{p.name}</td><td>{p.role}, {p.team}</td>
                      <td>{p.goal ?? (
                        <form className="row" onSubmit={(e) => { e.preventDefault(); run(`/api/people/${p.id}/goal`, { goal: goals[p.id] ?? "" }); }}>
                          <input aria-label={`Goal for ${p.name}`} placeholder="No goal yet" value={goals[p.id] ?? ""}
                            onChange={(e) => setGoals({ ...goals, [p.id]: e.target.value })} />
                          <button disabled={(goals[p.id] ?? "").trim().length < 10}>Save goal</button>
                        </form>
                      )}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
      <footer>
        Teams, people and work are invented. FastAPI, PostgreSQL, React and TypeScript. <a href="/docs">API reference</a>
      </footer>
    </main>
  );
}
