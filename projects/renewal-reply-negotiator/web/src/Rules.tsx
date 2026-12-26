import type { Account } from "./types";
import { mark, money, terms } from "./view";

export function Rules({ account: a }: { account: Account }) {
  return (
    <section aria-label="Price rules">
      <h2>What the agent may offer, per seat a year</h2>
      <ol className="steps">
        {a.steps.map((s, i) => {
          const m = mark(a, i);
          return (
            <li key={s.name} className={m}>
              <strong>{s.name}</strong> <span className="price">{money(s.unit_cents)}</span>
              <small>{s.condition}</small>
              {m === "offered" && <span className="tag">Last offer sent</span>}
              {m === "draft" && <span className="tag">In this draft</span>}
              {s.under_floor && <span className="tag stop">Full discount is under the floor</span>}
            </li>
          );
        })}
      </ol>
      <dl>
        <dt>Price per seat today</dt><dd>{money(a.unit_cents)}</dd>
        <dt>Floor per seat</dt><dd>{money(a.floor_cents)}</dd>
        <dt>Seats paid for</dt><dd>{a.seats}</dd>
        <dt>Seats in use</dt><dd>{a.active_seats}</dd>
      </dl>
      <p>Last offer sent: {terms(a.on_table)}, {money(a.on_table.total_cents)} a year</p>
      <p><small>If the rules can meet the discount asked for, the agent offers it at once, on the terms of that step. If
        not, it moves one step per reply. It does not go under the seats in use or under the price already offered. Below
        the floor, a person decides.</small></p>
    </section>
  );
}
