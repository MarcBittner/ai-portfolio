import { useState } from "react";
import { api } from "./api.ts";
import { money, progress, zulu } from "./format.ts";
import { RouteMap } from "./RouteMap.tsx";
import type { Desk, Flight, Option } from "./types.ts";

export function Dispatch({ desk, onChange }: { desk: Desk; onChange: (d: Desk) => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [cover, setCover] = useState<{ flight: number; options: Option[] }>();
  const tail = (id: number) => desk.aircraft.find((a) => a.id === id)!.tail;
  const flight = (id: number) => desk.flights.find((f) => f.id === id)!;
  const risky = new Set(desk.conflicts.map((c) => c.flight_id));

  async function send<T>(path: string, body: object, done: (data: T) => void) {
    setBusy(true); setError(undefined);
    const res = await api<T>(path, body);
    setBusy(false);
    if (res.error !== undefined) return setError(res.error);
    done(res.data);
  }

  const state = (f: Flight) => {
    if (risky.has(f.id)) return <span className="tag risk">at risk</span>;
    if (f.eta <= desk.clock) return "Landed";
    const late = Math.round((Date.parse(f.eta) - Date.parse(f.arrives_at)) / 60000);
    if (f.departs_at <= desk.clock) return late > 0 ? <span className="tag risk">airborne, {late} min late</span> : "Airborne";
    return "Scheduled";
  };
  const airborne = desk.flights.filter((f) => f.departs_at <= desk.clock && f.eta > desk.clock);

  return (
    <section>
      <div className="card bar">
        <strong>Desk clock {zulu(desk.clock)}</strong>
        <button disabled={busy} onClick={() => send<Desk>("/api/feed/advance", {}, (d) => { setCover(undefined); onChange(d); })}>Receive next 15 minutes of flight data</button>
      </div>
      {error && <p className="note bad" role="status">{error}</p>}
      {desk.conflicts.map((c) => {
        const late = flight(c.caused_by), next = flight(c.flight_id);
        const open = next.departs_at > desk.clock;
        return (
          <div className="note bad" key={c.flight_id}>
            <p><strong>{tail(next.aircraft_id)} will miss its turn.</strong> {late.origin} to {late.destination} now lands {zulu(late.eta)}. {next.origin} to {next.destination} leaves {zulu(next.departs_at)}, {c.minutes_short} minutes too soon.</p>
            {open && <button disabled={busy} onClick={() => send<{ candidates: Option[] }>(`/api/flights/${next.id}/reassign`, {}, (d) => setCover({ flight: next.id, options: d.candidates }))}>Find a tail to cover it</button>}
            {cover?.flight === next.id && (cover.options.length === 0 ? <p>No other tail can get there in time.</p> : cover.options.map((o) => (
              <p key={o.aircraft_id}>
                <button disabled={busy} onClick={() => send<Desk>(`/api/flights/${next.id}/reassign`, { aircraft_id: o.aircraft_id }, (d) => { setCover(undefined); onChange(d); })}>Move to {o.tail}</button>{" "}
                {o.category}, from {o.position}, cost to operate {money(o.cost!)}
              </p>
            )))}
          </div>
        );
      })}
      <div className="split">
        <div className="card">
          <h2>In the air now</h2>
          <RouteMap airports={desk.airports} label="Aircraft in the air"
            lines={airborne.map((f) => ({ from: f.origin, to: f.destination, style: f.eta > f.arrives_at ? "risk" as const : "live" as const }))}
            planes={airborne.map((f) => ({ key: f.id, from: f.origin, to: f.destination, at: progress(desk.clock, f.departs_at, f.eta), label: tail(f.aircraft_id), risk: f.eta > f.arrives_at }))} />
        </div>
        <div className="card">
          <h2>Flight data received</h2>
          {desk.reports.length === 0 ? <p className="sub">Nothing yet. Press the button above.</p> : (
            <div className="scroll"><table>
              <thead><tr><th>Flight</th><th>Sent</th><th>ETA</th><th>Result</th></tr></thead>
              <tbody>{desk.reports.map((r) => <tr key={r.id} className={r.outcome === "applied" ? "" : "off"}><td>{r.route}</td><td>{zulu(r.reported_at)}</td><td>{zulu(r.eta)}</td><td>{r.outcome}</td></tr>)}</tbody>
            </table></div>
          )}
        </div>
      </div>
      <div className="card">
        <h2>Schedule by tail</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Tail</th><th>Leg</th><th>Type</th><th>Departs</th><th>ETA</th><th>State</th></tr></thead>
            <tbody>
              {desk.aircraft.flatMap((a) => desk.flights.filter((f) => f.aircraft_id === a.id).map((f) => (
                <tr key={f.id} className={f.kind === "passenger" ? "" : "off"}>
                  <td>{a.tail}</td><td>{f.origin} → {f.destination}</td>
                  <td>{f.kind === "passenger" ? "Passengers" : f.kind === "ferry" ? "Positioning" : "Empty, for sale"}</td>
                  <td>{zulu(f.departs_at)}</td><td>{zulu(f.eta)}</td><td>{state(f)}</td>
                </tr>
              )))}
            </tbody>
          </table>
        </div>
      </div>
      {desk.booked.length > 0 && (
        <div className="card">
          <h2>Booked from your quotes</h2>
          <ul>{desk.booked.map((q) => <li key={q.id}>{q.origin} → {q.destination}, {zulu(q.departs_at)}, {tail(q.aircraft_id)}, {money(q.price)}</li>)}</ul>
        </div>
      )}
    </section>
  );
}
