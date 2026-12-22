import { useState } from "react";
import { call } from "./api";
import type { Act, Tab } from "./App";
import type { Appointment, Home, Payment } from "./types";
import { clock, money } from "./view";

export function Today({ home, act, busy, go }: { home: Home; act: Act; busy: boolean; go: (t: Tab) => void }) {
  const [card, setCard] = useState("on_file");
  const [tip, setTip] = useState(0);
  const today = home.appointments.filter((a) => a.starts.startsWith(home.today));
  const later = home.appointments.filter((a) => !a.starts.startsWith(home.today)).slice(0, 6);

  const charge = (a: Appointment) => act(async () => {
    const r = await call<{ payment: Payment; duplicate: boolean }>(`/api/appointments/${a.id}/charge`,
      { card, tip: Math.round(tip * 100) });
    const p = r.payment;
    if (r.duplicate) return `${a.client} was already charged. Nothing new was taken.`;
    if (p.status === "blocked") return `Blocked, nothing charged (risk ${p.risk}). ${p.reasons.join(". ")}.`;
    if (p.status === "held") return `Charged ${money(p.cents)}, held for your review (risk ${p.risk}). See Money.`;
    return `Paid: ${money(p.cents)} from ${a.client}.`;
  });

  return (
    <>
      <div className="stats">
        <div><span>Still to collect today</span><strong>{money(home.to_collect)}</strong></div>
        <button onClick={() => go("Money")}><span>Payments to check</span><strong>{home.needs_look}</strong></button>
        <button onClick={() => go("Messages")}><span>Clients waiting</span><strong>{home.waiting}</strong></button>
      </div>
      <h2>{home.today_label}</h2>
      <div className="row">
        <label>Pay with
          <select value={card} onChange={(e) => setCard(e.target.value)}>
            {Object.entries(home.cards).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <label>Tip ($)
          <input type="number" min={0} max={1000} value={tip} onChange={(e) => setTip(Math.max(0, Number(e.target.value)))} />
        </label>
      </div>
      <ul className="list">
        {today.map((a) => (
          <li key={a.id}>
            <div>
              <strong>{clock(a.starts)} · {a.pet}</strong>
              <small>{a.client} · {a.service} · {a.staff}, {a.resource}</small>
            </div>
            {a.payment ? <span className={`tag ${a.payment}`}>{a.payment === "held" ? "Held" : a.payment === "paid" ? "Paid" : "Refunded"}</span>
              : <button disabled={busy} onClick={() => charge(a)}>Charge {money(a.cents + Math.round(tip * 100))}</button>}
          </li>
        ))}
        {!today.length && <li>Nothing booked today.</li>}
      </ul>
      <h2>Coming up</h2>
      <ul className="list">
        {later.map((a) => (
          <li key={a.id}>
            <div>
              <strong>{a.label} · {a.pet}</strong>
              <small>{a.client} · {a.service} · {a.staff}, {a.resource}</small>
            </div>
            <button className="quiet" disabled={busy} onClick={() => act(async () => {
              const r = await call<{ offered_to: string }>(`/api/appointments/${a.id}/cancel`, {});
              return r.offered_to ? `Cancelled. The time was offered to ${r.offered_to}, who is on the waiting list.` : "Cancelled.";
            })}>Cancel</button>
          </li>
        ))}
      </ul>
    </>
  );
}
