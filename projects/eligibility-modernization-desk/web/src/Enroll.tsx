import { useState } from "react";
import type { State } from "./api";
import type { Send } from "./App";
import { eventWord } from "./words";

const blank = { name: "Applicant A-201", rating: 50, income: 48000, dependents: 1 };

export default function Enroll({ state, send }: { state: State; send: Send }) {
  const [form, setForm] = useState(blank);
  const number = (key: "rating" | "income" | "dependents", label: string, max: number) => (
    <label>{label}
      <input type="number" min={0} max={max} required value={form[key]}
        onChange={(e) => setForm({ ...form, [key]: Number(e.target.value) })} />
    </label>
  );
  return (
    <section aria-labelledby="h-new" className="card">
      <h2 id="h-new">New application and enrollment events</h2>
      <form className="row" onSubmit={(e) => {
        e.preventDefault();
        const { name, ...answers } = form;
        send("/api/applications", {
          name,
          facts: { ...answers, formerPow: false, purpleHeart: false, dishonorable: false, combat: false, yearsSinceCombat: 0 },
        });
      }}>
        <label>Applicant
          <input required maxLength={40} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </label>
        {number("rating", "Disability rating %", 100)}
        {number("income", "Household income $", 1000000)}
        {number("dependents", "Dependents", 15)}
        <button type="submit">Submit application</button>
      </form>
      <p>
        <button type="button" onClick={() => send("/api/downstream", { up: !state.downstreamUp })}>
          {state.downstreamUp ? "Take records system down" : "Bring records system back"}
        </button>{" "}
        Records system is <strong>{state.downstreamUp ? "up" : "down"}</strong>.
      </p>
      <p className="muted">
        Each enrollment is saved with an event in one transaction. Delivery retries with a growing delay, then parks the event.
      </p>
      {state.events.length === 0 ? <p>No enrollment events yet.</p> : (
        <div className="scroll" tabIndex={0} role="region" aria-label="Enrollment events">
          <table>
            <thead><tr><th>Enrollment</th><th>Delivery</th><th>Attempts</th></tr></thead>
            <tbody>
              {state.events.map((e) => (
                <tr key={e.id}><th scope="row">{e.summary}</th><td>{eventWord[e.status]}</td><td>{e.attempts}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {state.events.some((e) => e.status === "PARKED") && (
        <button type="button" onClick={() => send("/api/events/replay", {})}>Replay parked events</button>
      )}
    </section>
  );
}
