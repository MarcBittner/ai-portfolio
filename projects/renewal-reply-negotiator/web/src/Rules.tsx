import type { Account } from "./types";
import { mark, money, terms } from "./view";

export function Rules({ account: a }: { account: Account }) {
  return (
    <section aria-label="Price rules">
      <h2>What the agent may offer</h2>
      <ol className="steps">
        {a.steps.map((s, i) => {
          const m = mark(a, i);
          return (
            <li key={s.name} className={m}>
              <strong>{s.name}</strong> <span className="price">{money(s.unit_cents)}</span>
              <small>{s.condition}</small>
              {m === "offered" && <span className="tag">Last offer sent</span>}
              {m === "draft" && <span className="tag">In this draft</span>}
              {s.under_floor && <span className="tag stop">Reaches under the floor</span>}
            </li>
          );
        })}
      </ol>
      <dl>
        <dt>Price per seat today</dt><dd>{money(a.unit_cents)}</dd>
        <dt>Floor per seat</dt><dd>{money(a.floor_cents)}</dd>
        <dt>Seats paid for</dt><dd>{a.seats}</dd>
        <dt>Seats in use</dt><dd>{a.active_seats}</dd>
        <dt>Last offer sent</dt><dd>{terms(a.on_table)}: {money(a.on_table.total_cents)} a year</dd>
      </dl>
      <p><small>One step per reply. Never more than was asked. Never fewer seats than are in use. A sent offer is never
        made worse. Below the floor, a person decides.</small></p>
    </section>
  );
}
