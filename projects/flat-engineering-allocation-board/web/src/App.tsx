import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import Standards from "./Standards";
import type { Board, Decision, Forecast, Note, Plan } from "./types";
import { headline, move, setLanes } from "./view";
import "./style.css";

export default function App() {
  const [board, setBoard] = useState<Board>();
  const [plan, setPlan] = useState<Plan>();
  const [forecast, setForecast] = useState<Forecast>();
  const [decisions, setDecisions] = useState<Decision[]>([]);
  const [reason, setReason] = useState("");
  const [note, setNote] = useState<Note>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const latest = useRef(0);

  const fail = (e: unknown) => setError(e instanceof Error ? e.message : String(e));
  useEffect(() => {
    api<Board>("/api/board").then((b) => {
      setBoard(b); setPlan(b.plan); setForecast(b.forecast); setDecisions(b.decisions);
    }).catch(fail);
  }, []);

  if (!board || !plan || !forecast) return <main><p>{error || "Loading the quarter…"}</p></main>;

  const change = (next: Plan) => {
    const id = ++latest.current;
    setPlan(next); setNote(undefined); setError("");
    api<Forecast>("/api/forecast", { plan: next }).then((f) => { if (id === latest.current) setForecast(f); }).catch(fail);
  };
  const record = () => api<{ decisions: Decision[] }>("/api/decisions", { plan, reason })
    .then((r) => { setDecisions(r.decisions); setReason(""); setError(""); }).catch(fail);
  const draft = () => {
    setBusy(true);
    api<Note>("/api/note", { plan }).then(setNote).catch(fail).finally(() => setBusy(false));
  };
  const reset = () => api<{ decisions: Decision[] }>("/api/reset", {})
    .then((r) => setDecisions(r.decisions)).catch(fail);
  const startOver = () => { setReason(""); change(board.plan); reset(); };

  return (
    <main>
      <header>
        <h1>Engineering allocation board</h1>
        <p>One quarter at a made-up insurer: nine engineers, five initiatives, and the agents each team can actually review.</p>
        <p className={forecast.on_track < forecast.total ? "headline bad" : "headline good"} data-testid="headline">{headline(forecast)}</p>
        <button onClick={startOver}>Reset sample data</button>
        {error && <p className="bad" role="alert">{error}</p>}
      </header>

      <section>
        <h2>Initiatives</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Initiative</th><th>Engineers</th><th>Agent lanes</th><th>Review hours a week</th><th>Weeks needed / left</th><th>What to do</th></tr></thead>
            <tbody>
              {forecast.initiatives.map((r) => (
                <tr key={r.id} data-testid={`row-${r.id}`}>
                  <th scope="row">{r.name}<small>{r.risk} risk: {r.why_risk}</small></th>
                  <td>{r.engineers.join(", ") || "nobody"}</td>
                  <td className="lanes">
                    <button aria-label={`Fewer agent lanes on ${r.name}`} onClick={() => change(setLanes(plan, r.id, plan.lanes[r.id] - 1, board.max_lanes))}>−</button>
                    <b>{plan.lanes[r.id]}</b>
                    <button aria-label={`More agent lanes on ${r.name}`} onClick={() => change(setLanes(plan, r.id, plan.lanes[r.id] + 1, board.max_lanes))}>+</button>
                  </td>
                  <td>{r.review_hours} of {r.review_capacity}</td>
                  <td className={r.on_track ? "good" : "bad"}>{r.weeks_needed ?? "never"} / {r.weeks_left}</td>
                  <td>{r.note}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <h3>Who is where</h3>
        <div className="people">
          {Object.entries(plan.people).map(([person, at]) => (
            <label key={person}>{person}
              <select value={at} onChange={(e) => change(move(plan, person, e.target.value))}>
                {forecast.initiatives.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
              </select>
            </label>
          ))}
        </div>
        <div className="row">
          <input aria-label="Why this allocation" placeholder="Why this allocation" maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} />
          <button onClick={record}>Record decision</button>
        </div>
        <ul>{decisions.map((d) => <li key={d.id}>{d.created}: {d.on_track} of {forecast.total} on track. {d.reason}</li>)}</ul>
      </section>

      <Standards standards={board.standards} fields={board.fields} />

      <section>
        <h2>Board update</h2>
        <button onClick={draft} disabled={busy}>{busy ? "Writing…" : "Draft board update"}</button>
        {note && <blockquote data-testid="note"><p>{note.text}</p><small>Written by: {note.source}. Check: {note.checked}.</small></blockquote>}
      </section>
    </main>
  );
}
