import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { planResponse } from "../src/api.js";
import "./style.css";

type Plan = ReturnType<typeof planResponse>;

function App() {
  const [window_, setWindow] = useState(60);
  const [budget, setBudget] = useState(10);
  const [onRequest, setOnRequest] = useState<string[]>([]);
  const [data, setData] = useState<Plan>();
  const [error, setError] = useState("");

  useEffect(() => {
    const q = new URLSearchParams({ window: String(window_), budget: String(budget) });
    onRequest.forEach((k) => q.append("onRequest", k));
    let stale = false;
    fetch(`/api/plan?${q}`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then((d) => { if (!stale) { setData(d); setError(""); } })
      .catch((e) => !stale && setError(String(e)));
    return () => { stale = true; };
  }, [window_, budget, onRequest]);

  if (error) return <p className="bad">Could not load the plan: {error}</p>;
  if (!data) return <p>Loading…</p>;

  const name = (id: string) => data.people.find((p) => p.id === id)!.name;
  const label = (id: string) => data.permissions.find((p) => p.id === id)!.label;
  const s = data.summary;
  const groups = new Map<string, Plan["broken"]>();
  data.broken.forEach((e) => {
    const k = `${e.person}:${e.perm}`;
    groups.set(k, [...(groups.get(k) ?? []), e]);
  });

  return (
    <main>
      <h1>Which production access can we remove without stopping anyone's work?</h1>
      <p className="lede">
        90 days of access logs for a small company that holds farm and family business money: {s.events} events, 10 logins, 4 systems.
        The data is invented.
      </p>
      <section className="tiles">
        <Tile n={`${s.grantsUsed} of ${s.grants}`} t={`permissions actually used in ${window_} days of logs`} />
        <Tile n={`${s.riskCutPercent}%`} t={`of standing risk removed in ${data.daysSpent} engineer-days`} />
        <Tile n={String(data.broken.length)} t="routine actions that would be blocked" warn={data.broken.length > 0} />
        <Tile n={String(data.stopped.length)} t="unusual actions that would be stopped" />
      </section>

      <section>
        <h2>1. Fix first</h2>
        <div className="controls">
          <label>Engineer-days available: <b>{budget}</b>
            <input aria-label="Engineer-days available" type="range" min={0} max={15} step={0.5} value={budget} onChange={(e) => setBudget(Number(e.target.value))} />
          </label>
          <span>Log history to learn from:
            {[14, 30, 60].map((w) => (
              <button key={w} className={w === window_ ? "on" : ""} onClick={() => setWindow(w)}>{w} days</button>
            ))}
          </span>
        </div>
        <table>
          <thead><tr><th>Change</th><th>Why</th><th>Days</th><th>Risk points</th><th>Points per day</th><th>Decision</th></tr></thead>
          <tbody>
            {data.changes.map((c) => (
              <tr key={c.id} className={c.chosen ? "" : "wait"}>
                <td>{c.title}</td><td>{c.why}</td><td>{c.days}</td><td>{c.points}</td><td>{c.perDay}</td>
                <td>{c.chosen ? "Do now" : "Waits"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="note">Risk points add the impact (1 to 5) of every standing permission a change removes. Day estimates are assumptions.</p>
      </section>

      <section>
        <h2>2. Replay the last 30 days against the new access</h2>
        <p>{s.replayed} logged actions from days 61 to 90, none of them used to build the rules. {s.approvals} of them would go through after a one-hour approval.</p>
        <h3>Routine work that would be blocked</h3>
        {groups.size === 0 ? <p className="good">None. Everyone could still do the work in these logs.</p> : (
          <ul className="rows">
            {[...groups].map(([k, events]) => (
              <li key={k}>
                <div><b>{name(events[0].person)}</b>: {label(events[0].perm)} ({events.length}x)<br />
                  <small>Day {events[0].day}: {events[0].what}{events[0].ticket ? ` (${events[0].ticket})` : ""}</small></div>
                <button onClick={() => setOnRequest([...onRequest, k])}>Allow on request</button>
              </li>
            ))}
          </ul>
        )}
        {onRequest.length > 0 && <button className="link" onClick={() => setOnRequest([])}>Clear all on-request rules ({onRequest.length})</button>}
        <div className="two">
          <Events title="Unusual actions now stopped" list={data.stopped} name={name} />
          <Events title="Unusual actions that still get through" list={data.getsThrough} name={name} warn />
        </div>
      </section>

      <section>
        <h2>3. Who holds what, and what they use</h2>
        <table>
          <thead><tr><th>Login</th>{data.systems.map((x) => <th key={x.id}>{x.label}</th>)}</tr></thead>
          <tbody>
            {data.matrix.map((row) => (
              <tr key={row.person.id}>
                <td>{row.person.name}<br /><small>{row.person.role}</small></td>
                {row.systems.map((c) => (
                  <td key={c.system}>{c.held ? <>used {c.used} of {c.held}<br /><small>keeps {c.after}</small></> : "none"}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section>
        <h2>4. Database changes to review</h2>
        <pre>{data.sql || "-- No database change fits in the days available."}</pre>
        <p className="note">Nothing is executed. An engineer reads this and applies it.</p>
      </section>
    </main>
  );
}

function Tile({ n, t, warn }: { n: string; t: string; warn?: boolean }) {
  return <div className={warn ? "tile warn" : "tile"}><strong>{n}</strong><span>{t}</span></div>;
}

function Events({ title, list, name, warn }: { title: string; list: Plan["stopped"]; name: (id: string) => string; warn?: boolean }) {
  return (
    <div>
      <h3>{title} ({list.length})</h3>
      <ul className="events">
        {list.map((e, i) => (
          <li key={i} className={warn ? "bad" : ""}>Day {e.day}, {String(e.hour).padStart(2, "0")}:00. <b>{name(e.person)}</b>: {e.what}<br /><small>{e.reasons.join("; ")}</small></li>
        ))}
      </ul>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
