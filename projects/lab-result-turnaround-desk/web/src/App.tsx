import { useCallback, useEffect, useState } from "react";
import { call, type Board, type Result } from "./api";
import { Detail } from "./Detail";
import { bottleneck, waited } from "./view";

export function App() {
  const [board, setBoard] = useState<Board>();
  const [who, setWho] = useState("Dr. Ames");
  const [open, setOpen] = useState<Result>();
  const [received, setReceived] = useState<{ message_id: string; lab: string; outcome: string }[]>([]);
  const [error, setError] = useState("");

  const run = useCallback(async (work: () => Promise<unknown>) => {
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    }
    setBoard(await call<Board>("board"));
  }, []);
  useEffect(() => { void run(async () => undefined); }, [run]);

  if (!board) return <main>Loading…</main>;
  const s = board.stats;

  return (
    <main>
      <header>
        <div>
          <h1>Lab result follow-up desk</h1>
          <p>Every lab result, from the minute it arrives until the patient has heard from the clinic.</p>
        </div>
        <label>Signed in as{" "}
          <select value={who} onChange={(e) => setWho(e.target.value)}>
            {board.staff.map((n) => <option key={n}>{n}</option>)}
          </select>
        </label>
        <button className="quiet" onClick={() => run(async () => { await call("reset", {}); setOpen(undefined); setReceived([]); })}>
          Reset sample data
        </button>
      </header>

      <section className="totals">
        <div><span>Told within {s.target_hours} hours (goal {s.goal_percent}%)</span>
          <strong className={s.within_percent < s.goal_percent ? "miss" : ""}>{s.within_percent}%</strong>
          <small>over {s.told} told and {s.late_open} already late</small></div>
        <div><span>Typical time to tell a patient</span><strong>{waited(s.median_hours)}</strong><small>median</small></div>
        <div><span>Results still open</span><strong>{s.open}</strong><small>{s.late_open} past {s.target_hours} hours</small></div>
        <div><span>Where the time goes</span>
          <div className="split" aria-hidden="true">
            <i style={{ flexGrow: s.to_sign_off }} /><i style={{ flexGrow: s.to_tell }} />
          </div>
          <small>{waited(s.to_sign_off)} to sign off, {waited(s.to_tell)} more to tell. Most of the wait is {bottleneck(s.to_sign_off, s.to_tell)}.</small></div>
      </section>

      {error && <p role="alert">{error}</p>}

      <section className="panel">
        <div className="bar">
          <h2>Open results, most urgent first</h2>
          <button onClick={() => run(async () => setReceived(await call("receive", {})))}>Receive new lab files</button>
        </div>
        {received.length > 0 && (
          <ul className="received">
            {received.map((r) => <li key={r.message_id}><code>{r.message_id}</code> {r.lab}: <b>{r.outcome}</b></li>)}
          </ul>
        )}
        <div className="scroll">
          <table>
            <thead><tr><th>Patient</th><th>Panel</th><th>Finding</th><th>Waiting</th><th>Next step</th><th /></tr></thead>
            <tbody>
              {board.queue.map((r) => (
                <tr key={r.id} className={open?.id === r.id ? "selected" : ""}>
                  <td>{r.patient ?? `Unmatched (${r.mrn})`}<small>{r.message_id}</small></td>
                  <td>{r.panel}<small>{r.lab}</small></td>
                  <td><span className={`badge ${r.level.replace(/ /g, "-")}`}>{r.level}</span></td>
                  <td className={r.waited_hours > s.target_hours ? "miss" : ""}>{waited(r.waited_hours)}</td>
                  <td>{r.status}</td>
                  <td><button onClick={() => run(async () => setOpen(await call(`results/${r.id}/open`, { who })))}>Open</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {open && <Detail key={open.id} result={open} who={who} board={board} run={run} update={setOpen} />}

      <section className="grid">
        <div className="panel">
          <h2>Clinic target ranges</h2>
          <p><small>Tighter than the lab's own range. Change one and the flags follow.</small></p>
          {board.ranges.map((g) => (
            <form key={`${g.marker}${g.clinic_low}${g.clinic_high}`} className="range" onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              void run(async () => {
                await call(`ranges/${g.marker}`, { clinic_low: Number(f.get("low")), clinic_high: Number(f.get("high")) }, "PUT");
                if (open) setOpen(await call(`results/${open.id}/open`, { who }));
              });
            }}>
              <span>{g.marker} <small>{g.unit}</small></span>
              <input name="low" aria-label={`${g.marker} low`} type="number" step="any" defaultValue={g.clinic_low} />
              <input name="high" aria-label={`${g.marker} high`} type="number" step="any" defaultValue={g.clinic_high} />
              <button className="quiet">Save</button>
            </form>
          ))}
        </div>
        <div className="panel">
          <h2>Who looked at what</h2>
          <p><small>Every chart open and change is written down.</small></p>
          {board.log.length === 0 && <p>Nothing yet.</p>}
          <ul>
            {board.log.map((l, i) => (
              <li key={i}><span>{l.who} {l.action}</span><small>{l.message_id} · {new Date(l.at).toLocaleTimeString()}</small></li>
            ))}
          </ul>
        </div>
      </section>
      <footer>All patients, labs, staff and results are invented. Not medical software.</footer>
    </main>
  );
}
