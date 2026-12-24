import { useState } from "react";
import { isDate, short, toDay, toIso, workdays } from "./model/calendar";
import { budgetMinutes, frozenOn, spentMinutes, WINDOW_DAYS } from "./model/simulate";
import type { Change, Plan } from "./model/types";
import { thaw } from "./model/words";

export function Events({ plan, onEvent }: { plan: Plan; onEvent: (c: Change) => void }) {
  const { rules, people } = plan;
  const [service, setService] = useState(rules.services[0]?.name ?? "");
  const [minutes, setMinutes] = useState("6");
  const [date, setDate] = useState(rules.today);
  const [person, setPerson] = useState(people[0].id);
  const [from, setFrom] = useState(rules.today);
  const [to, setTo] = useState(() => toIso(toDay(rules.today) + 4));
  const [error, setError] = useState<{ on: "outage" | "out"; text: string } | null>(null);
  const say = (on: "outage" | "out") => error?.on === on && <p className="broke" role="alert">{error.text}</p>;

  const outage = () => {
    const m = Number(minutes);
    if (!(m > 0 && m <= 40320)) return setError({ on: "outage", text: "Minutes must be above 0 and at most 40320." });
    const age = isDate(date) ? toDay(rules.today) - toDay(date) : -1;
    if (age < 0 || age >= WINDOW_DAYS) return setError({ on: "outage", text: `The outage must be in the ${WINDOW_DAYS} days up to ${short(rules.today)}.` });
    setError(null);
    onEvent({ type: "outage", service, date, minutes: m });
  };
  const out = () => {
    if (!isDate(from) || !isDate(to) || from > to) return setError({ on: "out", text: "Fill in both days. The first must not be after the last." });
    if (to < rules.today || from > workdays(rules).at(-1)!) return setError({ on: "out", text: "Those days are outside the weeks this plan covers." });
    setError(null);
    onEvent({ type: "out", person, from, to });
  };

  return (
    <section>
      <h2>Then something happens</h2>
      <div className="events">
        <form onSubmit={(e) => { e.preventDefault(); outage(); }}>
          <h3>An outage</h3>
          {rules.services.length > 0 ? (
            <>
              <div className="fields">
                <label>Service<select value={service} onChange={(e) => setService(e.target.value)}>{rules.services.map((s) => <option key={s.name}>{s.name}</option>)}</select></label>
                <label>Minutes down<input type="number" step="any" value={minutes} onChange={(e) => setMinutes(e.target.value)} /></label>
                <label>On<input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></label>
                <button className="main">Log the outage</button>
              </div>
              {say("outage")}
              <ul className="budget">
                {rules.services.map((s) => {
                  const all = budgetMinutes(s.target), used = spentMinutes(rules, s.name, rules.today), frozen = frozenOn(rules, s.name, rules.today);
                  return (
                    <li key={s.name}>
                      <span><b>{s.name}</b>, target {s.target}%: {used.toFixed(1)} of {all.toFixed(1)} minutes used in {WINDOW_DAYS} days.</span>
                      <span className="meter"><i className={frozen ? "over" : ""} style={{ width: `${Math.min(100, (100 * used) / all)}%` }} /></span>
                      <span className={frozen ? "late" : ""}>{frozen ? `✕ Only security and reliability work may merge${thaw(plan, s.name) ? ` until ${short(thaw(plan, s.name)!)}` : ""}.` : "✓ Everything may merge."}</span>
                    </li>
                  );
                })}
              </ul>
            </>
          ) : <p>This plan has no service with an error budget.</p>}
        </form>
        <form onSubmit={(e) => { e.preventDefault(); out(); }}>
          <h3>Somebody is out</h3>
          <div className="fields">
            <label>Person<select value={person} onChange={(e) => setPerson(e.target.value)}>{people.map((p) => <option key={p.id}>{p.id}</option>)}</select></label>
            <label>From<input type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></label>
            <label>To<input type="date" value={to} onChange={(e) => setTo(e.target.value)} /></label>
            <button className="main">Mark as out</button>
          </div>
          {say("out")}
        </form>
      </div>
    </section>
  );
}
