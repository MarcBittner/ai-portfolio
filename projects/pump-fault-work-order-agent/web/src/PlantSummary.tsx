import { useEffect, useState } from "react";
import { call, type Summary } from "./api";
import { money } from "./view";

export function PlantSummary({ siteId }: { siteId: string }) {
  const [s, setS] = useState<Summary | null>(null);
  useEffect(() => { call<Summary>(`/api/sites/${siteId}/summary`).then(setS); }, [siteId]);
  if (!s) return <main><p>Loading…</p></main>;
  const tiles = [
    ["Net value confirmed", money(s.net_value)],
    ["Drafts used by the team", `${s.used} of ${s.reviewed} reviewed`],
    ["Edited before approval", String(s.edited)],
    ["Alarms with a draft", `${s.drafted} of ${s.alarms}`],
  ];
  return (
    <main className="page">
      <h2>For the plant manager: is it being used, and what is it worth?</h2>
      <div className="tiles">{tiles.map(([k, v]) => <div className="card" key={k}><span>{k}</span><strong>{v}</strong></div>)}</div>
      <section className="card">
        <h3>How the value is counted</h3>
        {s.value.length === 0 ? (
          <p>Nothing yet. A job counts only after it is approved and a technician confirms the fault.</p>
        ) : (
          <table>
            <thead><tr><th>Pump</th><th>Downtime avoided</th><th>Lost production avoided</th><th>Repair cost</th><th>Net</th></tr></thead>
            <tbody>{s.value.map((v) => (
              <tr key={v.asset}><td>{v.asset}</td><td>{v.hours} h</td><td>{money(v.avoided)}</td><td>{money(v.repair)}</td><td>{money(v.net)}</td></tr>
            ))}</tbody>
          </table>
        )}
        <p><small>Assumes {money(s.cost_per_hour)} per hour of lost production and that the pump would otherwise have failed. Both are estimates to agree with the site.</small></p>
      </section>
      <section className="card">
        <h3>Work orders</h3>
        {s.orders.length === 0 ? <p>None drafted yet.</p>
          : <ul>{s.orders.map((o) => <li key={o.id}><span className="pill">{o.status}</span> {o.title}</li>)}</ul>}
        <h3>Field feedback for the product team</h3>
        {s.feedback.length === 0 ? <p>No rejected or wrong drafts.</p> : <ul>{s.feedback.map((f) => <li key={f}>{f}</li>)}</ul>}
      </section>
    </main>
  );
}
