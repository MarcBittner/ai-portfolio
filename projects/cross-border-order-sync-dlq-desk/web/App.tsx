import { useEffect, useState } from "react";
import { call, type Order, type State } from "./api";

const EVENTS = [
  { eventId: "ev-3", seq: 3, status: "delivered" },
  { eventId: "ev-1", seq: 1, status: "picked_up" },
  { eventId: "ev-2", seq: 2, status: "in_transit" },
  { eventId: "ev-2", seq: 2, status: "in_transit" },
];

export function App() {
  const [s, setS] = useState<State | null>(null);
  const [samples, setSamples] = useState<Order[]>([]);
  const [note, setNote] = useState("");
  const [hs, setHs] = useState("6109.10");

  const refresh = () => call<State>("/api/state").then(setS);
  useEffect(() => {
    refresh();
    call<Order[]>("/api/samples").then(setSamples);
  }, []);

  const send = async (o: Order) =>
    call<{ duplicate: boolean }>("/api/webhooks/orders", o, { "idempotency-key": `oms-${o.id}` });

  const loadOrders = async () => {
    for (const o of samples) await send(o);
    setNote("5 orders accepted from the OMS webhook. Each is one queued job.");
    refresh();
  };
  const resend = async () => {
    const r = await send(samples[0]);
    setNote(r.duplicate ? "Same Idempotency-Key again: acknowledged, nothing queued twice." : "First delivery accepted.");
    refresh();
  };
  const drain = async () => {
    const r = await call<{ ran: number }>("/api/worker/drain", {});
    setNote(`Worker ran ${r.ran} carrier attempts on a virtual clock. Retries back off 2s, 4s, 8s, 16s.`);
    refresh();
  };
  const replay = async (id: string) => {
    await call(`/api/dlq/${id}/replay`, { hsCode: hs });
    await call("/api/worker/drain", {});
    setNote(`Dead job ${id} replayed with HS code ${hs}.`);
    refresh();
  };
  const track = async () => {
    for (const e of EVENTS) await call("/api/tracking/SO-1001", { ...e, at: "" });
    setNote("Four tracking events arrived late, out of order and once twice. Status stays delivered; the duplicate is dropped.");
    refresh();
  };
  const reset = async () => {
    await call("/api/reset", {});
    setNote("");
    refresh();
  };

  const dead = s?.jobs.filter((j) => j.state === "dead") ?? [];
  return (
    <main>
      <h1>Cross-border order sync desk</h1>
      <p className="lede">
        Orders arrive from a merchant's order system and must be booked with carriers whose APIs time out, overload and reject bad customs data. This desk shows
        how a Node.js and TypeScript service keeps that correct: idempotency keys, retries with backoff, a dead-letter queue, and tracking events that arrive out of order.
      </p>
      <section className="steps">
        <h2>Try it in four clicks</h2>
        <ol>
          <li><button onClick={loadOrders} disabled={samples.length === 0}>1. Receive 5 orders</button></li>
          <li><button onClick={resend} disabled={samples.length === 0}>2. Re-send order SO-1001</button></li>
          <li><button onClick={drain}>3. Run the worker</button></li>
          <li>
            <button onClick={track}>4. Send tracking events</button>
          </li>
          <li><button className="ghost" onClick={reset}>Reset</button></li>
        </ol>
        {note && <p className="note" role="status">{note}</p>}
        {s && <p className="counters">Duplicate webhooks absorbed: <b>{s.counters.webhookDuplicates}</b> · Double bookings prevented at the carrier: <b>{s.counters.carrierDuplicatesPrevented}</b> · Virtual clock: <b>{s.now / 1000}s</b></p>}
      </section>

      <section>
        <h2>Order queue (PostgreSQL role: jobs and idempotency keys)</h2>
        <table>
          <thead><tr><th>Job</th><th>Order</th><th>State</th><th>Attempts</th><th>Result</th></tr></thead>
          <tbody>
            {s?.jobs.map((j) => (
              <tr key={j.id}>
                <td>{j.id}</td><td>{j.orderId}</td>
                <td><span className={`pill ${j.state}`}>{j.state === "dead" ? "dead letter" : j.state}</span></td>
                <td>{j.attempts}</td><td>{j.bookingRef ?? j.lastError ?? "waiting"}</td>
              </tr>
            ))}
            {s && s.jobs.length === 0 && <tr><td colSpan={5}>No orders yet. Click 1.</td></tr>}
          </tbody>
        </table>
      </section>

      {dead.length > 0 && (
        <section className="dlq">
          <h2>Dead-letter queue</h2>
          {dead.map((j) => (
            <div key={j.id} className="dead">
              <p><b>{j.orderId}</b>: {j.lastError}</p>
              <label>HS code for replay <input value={hs} onChange={(e) => setHs(e.target.value)} /></label>
              <button onClick={() => replay(j.id)}>Replay {j.id}</button>
            </div>
          ))}
          <p className="hint">SO-1005 is rejected as not retryable, so it skips the retries. Replay it with 6109.10 and it books. SO-1004 never recovers: replaying it fails again.</p>
        </section>
      )}

      <section>
        <h2>Attempt log</h2>
        <ul className="log">
          {s?.attempts.map((a, i) => (
            <li key={i}><span>{(a.at / 1000).toFixed(0)}s</span> {a.jobId} attempt {a.n}: <b>{a.outcome}</b> — {a.detail}</li>
          ))}
        </ul>
      </section>

      <section>
        <h2>Tracking documents (Firestore role) and event rollup (ClickHouse / BigQuery role)</h2>
        {s?.tracking.map((t) => (
          <p key={t.shipmentId}><b>{t.shipmentId}</b> status <span className="pill done">{t.status}</span> events in order: {t.events.map((e) => `${e.seq}:${e.status}`).join(", ")}</p>
        ))}
        <table>
          <thead><tr><th>Carrier</th><th>Status</th><th>Events</th></tr></thead>
          <tbody>{s?.rollup.map((r) => <tr key={r.carrier + r.status}><td>{r.carrier}</td><td>{r.status}</td><td>{r.events}</td></tr>)}</tbody>
        </table>
      </section>
    </main>
  );
}
