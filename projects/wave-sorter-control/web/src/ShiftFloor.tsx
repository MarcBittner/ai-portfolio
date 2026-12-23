import { useEffect, useState } from "react";
import { Floor, Score, call } from "./api";

export default function ShiftFloor() {
  const [floor, setFloor] = useState<Floor | null>(null);
  const [score, setScore] = useState<Score | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const run = async (path: string, body?: unknown) => {
    setBusy(true);
    try {
      setFloor(await call<Floor>(path, body));
      setError("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    void run("floor");
    call<Score>("model").then(setScore).catch(() => undefined);
  }, []);

  if (!floor) return <p role="status">{error || "Loading the shift. The first load trains the finish-time model."}</p>;
  const missing = floor.waves.filter((w) => w.status === "Will miss").length;
  const shippedLate = floor.waves.filter((w) => w.status === "Shipped late").length;

  return (
    <>
      {error && <p className="error" role="alert">{error}</p>}
      <section className="panel">
        <div className="clock">
          <strong data-testid="clock">{floor.clock}</strong>
          <span data-testid="headline" className={missing || shippedLate ? "bad" : "good"}>
            {floor.done
              ? `Shift complete: ${shippedLate} of ${floor.waves.length} waves shipped late`
              : missing ? `${missing} wave(s) will miss the carrier cutoff` : "Every open wave is predicted to make its cutoff"}
          </span>
        </div>
        <div className="row">
          <button disabled={busy || floor.done} onClick={() => run("floor/tick", { minutes: 10 })}>Run 10 minutes</button>
          <button disabled={busy || floor.done} onClick={() => run("floor/tick", { minutes: 600 })}>Run to end of shift</button>
          <button disabled={busy || floor.done} onClick={() => run("floor/jam", { lane: "D2", minutes: 20 })}>Jam lane D2 (20 min)</button>
          <button disabled={busy} onClick={() => run("floor/reset", {})}>Restart shift</button>
        </div>
        <div className="row">
          <label>Release order{" "}
            <select value={floor.policy} onChange={(e) => run("floor/settings", { policy: e.target.value })}>
              <option value="largest">Largest wave first</option>
              <option value="cutoff">Earliest cutoff first</option>
            </select>
          </label>
          <label>Flex lane D4{" "}
            <select value={floor.flex ?? "off"} onChange={(e) => run("floor/settings", { flex: e.target.value })}>
              <option value="off">Closed</option>
              <option>Ground</option>
              <option>Air</option>
              <option>Freight</option>
            </select>
          </label>
        </div>
        {floor.advice.length > 0 && !floor.done && (
          <div className="advice">
            <b>Suggested now</b>
            {floor.advice.map((a) => (
              <button key={a.label} disabled={busy} onClick={() => run("floor/settings", { [a.action]: a.value })}>
                {a.label} (saves about {a.saves_min} late minutes)
              </button>
            ))}
          </div>
        )}
      </section>

      <section className="panel">
        <h2>Waves</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Wave</th><th>Status</th><th>Truck cutoff</th><th>Finish</th><th>Margin</th><th>Cartons left</th></tr></thead>
            <tbody>
              {floor.waves.map((w) => (
                <tr key={w.id}>
                  <td>{w.id}</td>
                  <td><span className={`tag ${w.status.replace(/ /g, "-").toLowerCase()}`}>{w.status}</span></td>
                  <td>{w.cutoff}</td>
                  <td>{w.finish}{w.done ? "" : " predicted"}</td>
                  <td>{w.margin_min >= 0 ? `+${w.margin_min}` : w.margin_min} min</td>
                  <td>{w.left} of {w.total}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {score && (
          <p className="note">
            Finish times come from a model fitted on {score.train_shifts} simulated shifts. On {score.test_shifts} shifts it
            never saw, it was off by {score.model_error_min} minutes on average; dividing cartons by line speed was off by {score.rate_math_error_min}.
          </p>
        )}
      </section>

      <section className="panel">
        <h2>Divert lanes</h2>
        <div className="lanes">
          {floor.lanes.map((l) => (
            <div key={l.id} className={l.down_min ? "lane down" : "lane"}>
              <b>{l.id} {l.carrier ?? "closed"}{l.flex ? " (flex)" : ""}</b>
              <span>{l.down_min ? `Jammed, ${l.down_min} min to clear` : `${l.rate} cartons a minute`}</span>
              <progress max={l.buffer} value={l.queued} aria-label={`${l.id} queue`} />
              <span>{l.queued} of {l.buffer} waiting, {l.packed} packed</span>
            </div>
          ))}
        </div>
        <p className="note">{floor.on_belt} cartons on the belt, {floor.recirculated} recirculations because a lane was full or jammed.</p>
      </section>

      <section className="panel">
        <h2>Event log</h2>
        <div className="scroll events">
          <table>
            <thead><tr><th>Time</th><th>Service</th><th>Topic</th><th>Data</th></tr></thead>
            <tbody>
              {floor.events.length === 0 && <tr><td colSpan={4}>No events yet. Run the shift.</td></tr>}
              {floor.events.map((e) => (
                <tr key={e.seq}><td>{e.clock}</td><td>{e.service}</td><td>{e.topic}</td><td>{Object.values(e.data).join(" · ")}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
