import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { type Board, type Change, headline, loadShare, statusClass, streamOf } from "./board";
import "./styles.css";

const STREAMS = ["Mobile", "Web", "Server", "Integrations", "Desktop"];

function App() {
  const [board, setBoard] = useState<Board>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function call(path: string, body?: Change) {
    setBusy(true);
    try {
      const res = await fetch(path, path === "/api/board" ? undefined : {
        method: "POST", headers: { "Content-Type": "application/json" }, body: body && JSON.stringify(body),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error ?? `The server answered ${res.status}.`);
      setBoard(data);
      setError("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => { void call("/api/board"); }, []);
  if (!board) return <main>{error || "Loading the roadmap..."}</main>;
  const change = (c: Change) => void call("/api/plan", c);
  const s = board.summary;

  return (
    <main aria-busy={busy}>
      <header>
        <div>
          <h1>Can this team deliver the roadmap?</h1>
          <p className="sub">Supply chain product roadmap against the capacity and velocity of one cross-functional team. Two-week sprints from January 2027. All data is invented.</p>
        </div>
        <button className="quiet" onClick={() => void call("/api/reset")} disabled={busy}>Reset sample data</button>
      </header>

      <section className={`verdict ${s.promisedLate ? "will-miss" : s.misses + s.atRisk ? "at-risk" : "on-track"}`}>
        <strong>{headline(board)}</strong>
        <span>{s.onTrack} on track · {s.atRisk} at risk · {s.misses} will miss · {s.deferred} deferred</span>
      </section>
      {error && <p className="error" role="alert">{error}</p>}

      <section className="card">
        <h2>Roadmap, in priority order</h2>
        <table>
          <thead><tr><th>Priority</th><th>Item</th><th>Story points</th><th>Due</th><th>Forecast</th><th>Status</th><th></th></tr></thead>
          <tbody>
            {board.items.map((i, n) => (
              <tr key={i.id} className={i.status === "Deferred" ? "deferred" : ""} data-item={i.id}>
                <td className="nowrap">
                  <span className="rank">{n + 1}</span>
                  <button className="arrow" aria-label={`Raise ${i.name}`} disabled={busy || n === 0} onClick={() => change({ type: "up", itemId: i.id })}>▲</button>
                  <button className="arrow" aria-label={`Lower ${i.name}`} disabled={busy || n === board.items.length - 1} onClick={() => change({ type: "down", itemId: i.id })}>▼</button>
                </td>
                <td><b>{i.name}</b><small>{i.promised ? <em>Promised to {i.customer}</em> : `For ${i.customer}`}</small></td>
                <td><small>{Object.entries(i.points).map(([k, v]) => `${k} ${v}`).join(" · ")}</small></td>
                <td className="nowrap">{i.target}</td>
                <td className="nowrap">{i.typical ?? "not planned"}{i.slow && <small>slow run: {i.slow}</small>}</td>
                <td><span className={`badge ${statusClass(i.status)}`}>{i.status}</span>{i.status !== "On track" && i.heldUpBy && <small>held up by {i.heldUpBy}</small>}</td>
                <td><button className="quiet" disabled={busy} onClick={() => change({ type: i.status === "Deferred" ? "restore" : "defer", itemId: i.id })}>{i.status === "Deferred" ? "Restore" : "Defer"}</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <div className="columns">
        <section className="card">
          <h2>Trade-offs{board.about ? `: ${board.about}` : ""}</h2>
          {board.options.length === 0 && <p>{board.about ? "No single change helps. Defer work or change a date." : "Nothing is late or at risk."}</p>}
          {board.options.map((o) => (
            <div className="option" key={o.label}>
              <div>
                <b>{o.label}</b>
                <small className="gain">Gains: {o.better.join("; ")}</small>
                <small className={o.worse.length ? "cost" : ""}>{o.worse.length ? `Costs: ${o.worse.join("; ")}` : o.change.type === "hire" ? "Costs: one hire to recruit and onboard" : "No other item changes status"}</small>
              </div>
              <button disabled={busy} onClick={() => change(o.change)}>Apply</button>
            </div>
          ))}
        </section>

        <section className="card">
          <h2>Status report for leadership</h2>
          <pre data-testid="report">{board.report}</pre>
          <button disabled={busy} onClick={() => void call("/api/report")}>Save as sent</button>
          <small>{board.lastSent ? `Report ${board.lastSent.id} saved. The draft above compares with it.` : "No report saved yet."}</small>
        </section>
      </div>

      <section className="card">
        <h2>Team capacity and velocity</h2>
        <div className="streams">
          {board.streams.map((st) => {
            const share = loadShare(st);
            return (
              <div className="stream" key={st.stream} data-stream={st.stream}>
                <h3>{st.stream}</h3>
                <p>{st.velocity} points per engineer per sprint <small>slow run: {st.slowVelocity}</small></p>
                <div className="bar"><span className={st.shortBy ? "over" : ""} style={{ width: `${Math.min(100, share * 100)}%` }} /></div>
                <small>{st.demand} points wanted, {st.capacity} possible in 12 sprints</small>
                <small className={st.shortBy ? "cost" : "gain"}>{st.shortBy ? `Short ${st.shortBy} points by sprint ${st.shortAtSprint}` : "Every due date is covered at normal pace"}</small>
                <ul>
                  {board.engineers.filter((e) => streamOf(board, e.id) === st.stream).map((e) => (
                    <li key={e.id}>
                      {e.name}{e.stream !== st.stream && <small>from {e.stream}</small>}
                      <select aria-label={`Move ${e.name}`} value={st.stream} disabled={busy} onChange={(ev) => change({ type: "move", engineerId: e.id, stream: ev.target.value })}>
                        {STREAMS.map((x) => <option key={x}>{x}</option>)}
                      </select>
                    </li>
                  ))}
                  {board.hires.filter((h) => h.stream === st.stream).map((h) => (
                    <li key={`h${h.id}`} className="hire">New hire, sprint {h.startSprint}
                      <button className="arrow" aria-label={`Cancel ${st.stream} hire`} disabled={busy} onClick={() => change({ type: "cancel-hire", hireId: h.id })}>✕</button>
                    </li>
                  ))}
                </ul>
                <button className="quiet" disabled={busy} onClick={() => change({ type: "hire", stream: st.stream, sprint: board.earliestHireSprint })}>Plan a hire</button>
              </div>
            );
          })}
        </div>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
