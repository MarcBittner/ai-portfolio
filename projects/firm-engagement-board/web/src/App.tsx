import { useCallback, useEffect, useState } from "react";
import { call } from "./api";
import { Detail } from "./Detail";
import type { Board } from "./types";
import { byStage, missing, money } from "./view";

export function App() {
  const [board, setBoard] = useState<Board>();
  const [selected, setSelected] = useState<number>();
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      setBoard(await call<Board>("/api/board"));
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  useEffect(() => void refresh(), [refresh]);

  const current = board?.engagements.find((e) => e.id === selected);

  return (
    <main>
      <header>
        <div>
          <h1>Firm engagement board</h1>
          <p>Practice management for an accounting firm: what is stuck on a client, what will miss its date, and what has not been billed.</p>
        </div>
        <button className="quiet" onClick={async () => { await call("/api/reset", undefined, "POST"); setSelected(undefined); refresh(); }}>
          Reset sample data
        </button>
      </header>
      <ol className="steps">
        <li>Open <b>Alder Dental Group</b> (at risk).</li>
        <li>Draft the follow-up email for the missing documents.</li>
        <li>Mark both documents received, then complete the next task.</li>
        <li>Log an hour and watch unbilled value move.</li>
      </ol>
      {error && <p role="alert">{error}</p>}
      {!board ? <p>Loading the firm…</p> : (
        <>
          <section className="totals">
            <div><strong>{board.totals.open}</strong>open engagements</div>
            <div><strong>{board.totals.waiting}</strong>waiting on client</div>
            <div><strong>{board.totals.at_risk}</strong>at risk or overdue</div>
            <div><strong>{money(board.totals.unbilled)}</strong>unbilled time</div>
          </section>
          <section className="board">
            {byStage(board.engagements).map((column) => (
              <div key={column.stage} className="column">
                <h2>{column.stage}</h2>
                {column.items.map((e) => (
                  <button key={e.id} className={`card ${e.id === selected ? "selected" : ""}`} onClick={() => setSelected(e.id)}>
                    <b>{e.client}</b>
                    <span>{e.service}</span>
                    <span className={`badge ${e.risk}`}>{e.risk === "ok" ? "on track" : e.risk}</span>
                    <small>Due {e.due} · {e.owner}{missing(e).length > 0 && ` · ${missing(e).length} doc(s) missing`}</small>
                  </button>
                ))}
              </div>
            ))}
          </section>
          {current && <Detail key={current.id} engagement={current} staff={board.staff} onChange={refresh} />}
          <section className="panel">
            <h2>Team workload</h2>
            {board.staff.map((s) => (
              <label key={s.id} className="load">
                <span>{s.name}</span>
                <meter max={s.weekly_hours} value={s.open_hours} />
                <span>{s.open_hours} h open of {s.weekly_hours} h week</span>
              </label>
            ))}
          </section>
        </>
      )}
      <footer>
        Sample firm and clients are invented. FastAPI REST API, PostgreSQL, React and TypeScript. <a href="/docs">API reference</a>
      </footer>
    </main>
  );
}
