import { useEffect, useState } from "react";
import { call } from "./api";
import type { Act } from "./App";
import type { Home, Result, Slot } from "./types";
import { addDays, clock, money } from "./view";

export function Book({ home, act, busy, tick }: { home: Home; act: Act; busy: boolean; tick: number }) {
  const [clientId, setClient] = useState(4);
  const [serviceId, setService] = useState(1);
  const [day, setDay] = useState(addDays(home.today, 7));
  const [repeat, setRepeat] = useState(0);
  const [times, setTimes] = useState(4);
  const [slots, setSlots] = useState<Slot[]>([]);
  const [done, setDone] = useState<{ series: number | null; results: Result[] } | null>(null);

  useEffect(() => {
    if (!day) return;
    call<Slot[]>(`/api/slots?service_id=${serviceId}&day=${day}&client_id=${clientId}`).then(setSlots).catch(() => setSlots([]));
  }, [serviceId, day, clientId, tick]);

  const book = (s: Slot) => act(async () => {
    const r = await call<{ series: number | null; results: Result[] }>("/api/appointments",
      { client_id: clientId, service_id: serviceId, starts: s.starts, every_weeks: repeat, times });
    setDone(r);
    const n = r.results.filter((x) => x.state !== "skipped").length;
    return `Booked ${n} visit${n === 1 ? "" : "s"}.`;
  });

  return (
    <>
      <div className="row">
        <label>Client
          <select value={clientId} onChange={(e) => setClient(Number(e.target.value))}>
            {home.clients.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.pet})</option>)}
          </select>
        </label>
        <label>Service
          <select value={serviceId} onChange={(e) => setService(Number(e.target.value))}>
            {home.services.map((s) => <option key={s.id} value={s.id}>{s.name}, {s.minutes} min</option>)}
          </select>
        </label>
        <label>Day
          <input type="date" min={home.today} value={day} onChange={(e) => setDay(e.target.value)} />
        </label>
        <label>Repeat
          <select value={repeat} onChange={(e) => setRepeat(Number(e.target.value))}>
            <option value={0}>Just once</option>
            <option value={2}>Every 2 weeks</option>
            <option value={4}>Every 4 weeks</option>
            <option value={6}>Every 6 weeks</option>
          </select>
        </label>
        {repeat > 0 && (
          <label>Visits
            <select value={times} onChange={(e) => setTimes(Number(e.target.value))}>
              {[2, 3, 4, 6].map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          </label>
        )}
      </div>
      {done && (
        <section className="card">
          <h2>Booked</h2>
          <ul className="list">
            {done.results.map((r, i) => (
              <li key={i}>
                <div>
                  <strong>{r.label}</strong>
                  <small>{[r.staff, r.resource, r.note].filter(Boolean).join(" · ")}</small>
                </div>
                <span className={`tag ${r.state}`}>{r.state}{r.cents ? ` · ${money(r.cents)}` : ""}</span>
              </li>
            ))}
          </ul>
          {done.series && <a href={`/api/series/${done.series}.ics`}>Add all to my calendar (.ics)</a>}
        </section>
      )}
      <h2>Open times</h2>
      {slots[0] && (
        <p className="price">
          <strong>{money(slots[0].cents)}</strong> {slots[0].why.join(", ") || "Standard price"}
        </p>
      )}
      <div className="slots">
        {slots.map((s) => (
          <button key={s.starts} disabled={busy} onClick={() => book(s)}>
            {clock(s.starts)}<small>{s.staff}</small>
          </button>
        ))}
      </div>
      {!slots.length && <p>No open times that day.</p>}
    </>
  );
}
