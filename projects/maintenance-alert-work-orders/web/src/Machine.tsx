import { useEffect, useState } from "react";
import { call } from "./api";
import type { Board, Draft, Machine, Order, Reading } from "./types";
import { changes, line } from "./view";

const SIGNALS = [["vibration", "Vibration, mm/s"], ["temperature", "Temperature, °C"], ["current", "Motor current, A"]] as const;

export function MachinePanel({ machine, board, onChange }: { machine: Machine; board: Board; onChange: () => void }) {
  const [readings, setReadings] = useState<Reading[]>([]);
  const [draft, setDraft] = useState<Draft>();
  const [status, setStatus] = useState("");
  const [actual, setActual] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    call<Reading[]>(`/api/machines/${machine.id}/readings`).then(setReadings, (e) => setError(e.message));
  }, [machine.id]);

  async function run(name: string, work: () => Promise<void>) {
    setBusy(name);
    setError("");
    try {
      await work();
      onChange();
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy("");
  }

  const make = () => run("draft", async () => {
    setDraft(await call<Draft>(`/api/machines/${machine.id}/draft`, undefined, "POST"));
    setStatus("");
  });
  const reword = () => run("reword", async () => {
    const order = await call<Order>(`/api/drafts/${draft!.id}/reword`, undefined, "POST");
    setDraft({ ...draft!, order });
  });
  const review = (approve: boolean) => run("review", async () => {
    await call(`/api/drafts/${draft!.id}/review`, { approve, correct_mode: approve ? null : actual });
    setStatus(approve ? "Approved. Ready for the technician." : "Rejected. Your correction is now a test case for the next release check.");
  });

  const order = draft?.order;
  return (
    <section>
      <h2>{machine.id} {machine.name}</h2>
      <p className="muted">Three weeks of hourly readings. The shaded two weeks are this machine's normal. Change now: {changes(machine.change).join(", ")} (vibration, temperature, current).</p>
      <div className="charts">
        {readings.length > 0 && SIGNALS.map(([key, label]) => (
          <figure key={key}>
            <figcaption>{label}</figcaption>
            <svg viewBox="0 -4 300 68" preserveAspectRatio="none" role="img" aria-label={label}>
              <rect x="0" y="-4" width="200" height="68" />
              <path d={line(readings.map((r) => r[key]), 300, 60)} />
            </svg>
          </figure>
        ))}
      </div>
      <button onClick={make} disabled={!machine.alert || busy !== ""}>Draft work order</button>
      {!machine.alert && <p className="muted">The production version ({board.version}) raises no alert for this machine.</p>}
      {error && <p role="alert">{error}</p>}
      {order && draft && (
        <article className="order">
          <h3>{order.title}</h3>
          <p><b>{order.priority} priority.</b> {board.modes[order.failure_mode]}, {Math.round(order.confidence * 100)}% model score. About {order.hours} h. Made by {draft.version}.</p>
          <p>{order.summary}</p>
          <p className="muted">Summary: {order.written_by}. {order.check}.</p>
          <ol>{order.steps.map((s) => <li key={s}>{s}</li>)}</ol>
          <p><b>Parts:</b> {order.parts.join(", ") || "none proposed"}</p>
          <p><b>Based on past work orders</b></p>
          <ul>{draft.found.filter((f) => order.cites.includes(f.id)).map((f) => <li key={f.id}><b>{f.id}</b> {f.title}. {f.notes}</li>)}</ul>
          <button className="quiet" onClick={reword} disabled={busy !== "" || status !== "" || !order.cites.length}>
            {busy === "reword" ? "Writing…" : "Rewrite summary with AI"}
          </button>
          {status ? <p role="status">{status}</p> : (
            <div className="row">
              <button onClick={() => review(true)} disabled={busy !== ""}>Approve</button>
              <label>What was really wrong?{" "}
                <select value={actual} onChange={(e) => setActual(e.target.value)}>
                  <option value="">Choose</option>
                  {Object.entries(board.modes).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </label>
              <button className="quiet" onClick={() => review(false)} disabled={busy !== "" || !actual}>Reject</button>
            </div>
          )}
        </article>
      )}
    </section>
  );
}
