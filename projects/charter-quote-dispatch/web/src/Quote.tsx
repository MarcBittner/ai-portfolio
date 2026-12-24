import { useState } from "react";
import { api } from "./api.ts";
import { duration, fromInput, money, toInput, zulu } from "./format.ts";
import { RouteMap, type Line } from "./RouteMap.tsx";
import type { Desk, Option } from "./types.ts";

type Trip = { origin: string; destination: string; departs: string; passengers: number };

export function Quote({ desk, onBooked }: { desk: Desk; onBooked: (d: Desk) => void }) {
  const [trip, setTrip] = useState<Trip>({ origin: "KTEB", destination: "KVNY", departs: toInput(desk.clock, 74), passengers: 6 });
  const [options, setOptions] = useState<Option[]>([]);
  const [picked, setPicked] = useState<number>();
  const [message, setMessage] = useState<{ text: string; bad: boolean }>();
  const [busy, setBusy] = useState(false);

  async function price(next: Trip) {
    setTrip(next); setBusy(true); setMessage(undefined);
    const res = await api<{ options: Option[] }>("/api/quotes", {
      origin: next.origin, destination: next.destination, departs_at: fromInput(next.departs), passengers: next.passengers,
    });
    setBusy(false);
    if (res.error !== undefined) { setOptions([]); setPicked(undefined); return setMessage({ text: res.error, bad: true }); }
    setOptions(res.data.options);
    setPicked(res.data.options.find((o) => o.available)?.aircraft_id);
  }

  async function book(option: Option) {
    setBusy(true);
    const res = await api<Desk>(`/api/quotes/${option.quote_id}/book`, {});
    setBusy(false);
    if (res.error !== undefined) return setMessage({ text: res.error, bad: true });
    onBooked(res.data);
    setMessage({ text: `${option.tail} is booked. See it on the Dispatch board.`, bad: false });
  }

  const chosen = options.find((o) => o.aircraft_id === picked);
  const lines: Line[] = chosen ? [
    ...(chosen.backhaul ? [] : [...chosen.ferry!, ...chosen.back!]).map((l) => ({ from: l.from, to: l.to, style: "empty" as const })),
    ...chosen.live!.map((l) => ({ from: l.from, to: l.to, style: "live" as const })),
  ] : [];
  const airportSelect = (field: "origin" | "destination") => (
    <select value={trip[field]} onChange={(e) => setTrip({ ...trip, [field]: e.target.value })}>
      {desk.airports.map((a) => <option key={a.code} value={a.code}>{a.code} · {a.city}</option>)}
    </select>
  );

  return (
    <section>
      <form className="card trip" onSubmit={(e) => { e.preventDefault(); price(trip); }}>
        <label>From {airportSelect("origin")}</label>
        <label>To {airportSelect("destination")}</label>
        <label>Departure (UTC) <input type="datetime-local" required value={trip.departs} onChange={(e) => setTrip({ ...trip, departs: e.target.value })} /></label>
        <label>Passengers <input type="number" min={1} max={14} required value={trip.passengers} onChange={(e) => setTrip({ ...trip, passengers: Number(e.target.value) })} /></label>
        <button disabled={busy}>Price this trip</button>
        <button type="button" className="quiet" disabled={busy}
          onClick={() => price({ origin: "KLAS", destination: "KVNY", departs: toInput(desk.clock, 27), passengers: 4 })}>
          Try an empty leg: Las Vegas to Van Nuys
        </button>
      </form>
      {message && <p className={message.bad ? "note bad" : "note good"} role="status">{message.text}</p>}
      {options.length > 0 && (
        <div className="split">
          <div className="card">
            <h2>Every tail, cheapest first</h2>
            <div className="scroll">
              <table>
                <thead><tr><th>Tail</th><th>Aircraft</th><th>Routing</th><th className="num">Time</th><th className="num">Price</th></tr></thead>
                <tbody>
                  {options.map((o) => (
                    <tr key={o.aircraft_id} className={o.aircraft_id === picked ? "picked" : o.available ? "" : "off"}>
                      <td>{o.available ? <button className="link" onClick={() => setPicked(o.aircraft_id)}>{o.tail}</button> : o.tail}</td>
                      <td>{o.category}</td>
                      <td>{o.available ? (o.fuel_stops!.length ? `Fuel at ${o.fuel_stops!.join(", ")}` : "Nonstop") : o.reason}{o.backhaul && <span className="tag">empty leg</span>}</td>
                      <td className="num">{o.available ? duration(o.departs_at!, o.arrives_at!) : ""}</td>
                      <td className="num">{o.available ? money(o.price!) : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          {chosen ? (
            <div className="card">
              <h2>{chosen.tail}: {money(chosen.price!)}</h2>
              <p className="sub">Lands {zulu(chosen.arrives_at!)}. Starts from {chosen.position}. Cost {money(chosen.cost!)}, floor {money(chosen.floor!)}.</p>
              <RouteMap airports={desk.airports} lines={lines} label="Proposed routing" />
              <p className="legend"><i className="live" /> passengers <i className="empty" /> flying empty</p>
              <div className="scroll">
                <table>
                  <tbody>
                    {chosen.lines!.map((l) => <tr key={l.label}><td>{l.label}<small>{l.why}</small></td><td className="num">{money(l.amount)}</td></tr>)}
                  </tbody>
                </table>
              </div>
              <button disabled={busy} onClick={() => book(chosen)}>Book {chosen.tail}</button>
            </div>
          ) : <div className="card">No tail can fly this trip. Each row says why.</div>}
        </div>
      )}
    </section>
  );
}
