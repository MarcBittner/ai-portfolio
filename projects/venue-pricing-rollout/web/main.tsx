import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { CustomerView, Settings, State } from "../src/types";
import "./style.css";

const day = (iso: string) => new Date(iso.slice(0, 10) + "T00:00Z").toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", timeZone: "UTC" });
const money = (n: number) => `$${n.toLocaleString("en-US", { maximumFractionDigits: 2 })}`;

const CHOICES: { key: keyof Settings; label: string; options?: [string, string][] }[] = [
  { key: "priceColumn", label: "Price column" },
  { key: "priceUnit", label: "Price is stored in", options: [["dollars", "dollars"], ["cents", "cents"]] },
  { key: "cancelled", label: "Cancelled bookings", options: [["sold", "count as sold"], ["free", "free the place"]] },
  { key: "holds", label: "Private holds", options: [["price", "price them"], ["skip", "leave alone"]] },
  { key: "promos", label: "Marketing offers", options: [["ignore", "reprice them"], ["keep", "keep the offer price"]] },
];

function App() {
  const [state, setState] = useState<State | null>(null);
  const [selected, setSelected] = useState("studio");
  const [error, setError] = useState("");

  const call = async (path: string, body?: unknown) => {
    setError("");
    const res = await fetch(path, body === undefined && path === "/api/state" ? undefined : { method: "POST", body: body ? JSON.stringify(body) : undefined });
    const data = await res.json();
    if (res.ok) setState(data);
    else setError(data.error);
  };
  useEffect(() => void call("/api/state"), []);

  if (!state) return <main>Loading…</main>;
  const c = state.customers.find((x) => x.id === selected) as CustomerView;
  const live = c.status === "Live";

  return (
    <main>
      <header>
        <div>
          <h1>Venue pricing rollout</h1>
          <p>Put dynamic pricing live inside a venue's or studio's own booking system, without repricing private holds or breaking a marketing offer.</p>
        </div>
        <button className="quiet" onClick={() => call("/api/reset")}>Reset sample data</button>
      </header>

      <nav>
        {state.customers.map((x) => (
          <button key={x.id} className={x.id === selected ? "card on" : "card"} onClick={() => { setSelected(x.id); setError(""); }}>
            <b>{x.name}</b>
            <span>Go-live due {day(x.goLive)} · {x.daysLeft} days</span>
            <span className={`pill ${x.status === "Live" || x.status === "Ready" ? "good" : x.status === "Checks failing" ? "bad" : ""}`}>{x.status}</span>
          </button>
        ))}
      </nav>

      <section>
        <h2>1. Connect the {c.system}</h2>
        <div className="scroll">
          <table>
            <thead><tr>{c.columns.map((k) => <th key={k}>{k}</th>)}</tr></thead>
            <tbody>{c.sample.map((r, i) => <tr key={i}>{c.columns.map((k) => <td key={k}>{r[k]}</td>)}</tr>)}</tbody>
          </table>
        </div>
        <p className="note">Owner's rules: prices from {money(c.floor)} to {money(c.ceiling)}. {c.promo.name} is advertised at {money(c.promo.price)} on {day(c.promo.day)} at {c.promo.time}.</p>
        <div className="choices">
          {CHOICES.map((ch) => (
            <label key={ch.key}>
              {ch.label}
              <select value={c.settings[ch.key]} disabled={live} onChange={(e) => call(`/api/settings/${c.id}`, { [ch.key]: e.target.value })}>
                {(ch.options ?? c.priceColumns.map((p): [string, string] => [p, p])).map(([v, text]) => <option key={v} value={v}>{text}</option>)}
              </select>
            </label>
          ))}
        </div>
        <div className="actions">
          <button onClick={() => call(`/api/dry-run/${c.id}`)} disabled={live}>Dry run</button>
          <button onClick={() => call(`/api/go-live/${c.id}`)} disabled={c.status !== "Ready" && !live}>Go live</button>
          <button className="quiet" onClick={() => call(`/api/roll-back/${c.id}`)} disabled={!live}>Roll back</button>
          <button className="quiet" onClick={() => call(`/api/save-playbook/${c.id}`)} disabled={!live}>Save as playbook</button>
          <button className="quiet" onClick={() => call(`/api/apply-playbook/${c.id}`)} disabled={live || !state.playbook}>Apply playbook</button>
        </div>
        {error && <p className="error" role="alert">{error}</p>}
        {c.log.length > 0 && <ul className="log">{c.log.map((line, i) => <li key={i}>{line}</li>)}</ul>}
      </section>

      {c.plan && (
        <>
          <section>
            <h2>2. Go-live checks</h2>
            <ul className="checks">
              {c.plan.checks.map((k) => (
                <li key={k.name} className={k.ok ? "good" : "bad"}>
                  <b>{k.ok ? "Pass" : "Fail"}</b> {k.name}<span>{k.detail}</span>
                </li>
              ))}
            </ul>
            {c.plan.duplicates > 0 && <p className="note">{c.plan.duplicates} repeated row in the export was counted once.</p>}
          </section>
          <section>
            <h2>3. New prices for unsold time</h2>
            <p className="note">{c.plan.quotes.length} slots priced: {c.plan.quotes.filter((q) => q.price > q.was).length} up, {c.plan.quotes.filter((q) => q.price < q.was).length} down.</p>
            <div className="scroll">
              <table>
                <thead><tr><th>Day</th><th>Time</th><th>Open</th><th>Now</th><th>New</th><th>Why</th></tr></thead>
                <tbody>
                  {c.plan.quotes.map((q) => (
                    <tr key={q.id}>
                      <td>{day(q.starts)}</td><td>{q.starts.slice(11)}</td><td>{q.open}</td><td>{money(q.was)}</td>
                      <td className={q.price > q.was ? "up" : q.price < q.was ? "down" : ""}>{money(q.price)}</td><td>{q.why}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
      <footer>Both businesses and all bookings are invented. Sample date: {day("2027-01-04")}. Visitors share this data.</footer>
    </main>
  );
}

createRoot(document.getElementById("root") as HTMLElement).render(<App />);
