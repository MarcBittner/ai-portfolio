import { useState } from "react";
import { count, hours, type Review, type Ticket } from "./api";

function story(t: Ticket): string {
  if (!t.solved) return "Nobody in this plan may take it, or it was not finished in the four weeks after the log.";
  const who = t.people > 1 ? `${t.people} people ${t.impact}` : t.impact === "waits" ? "nobody blocked" : `1 person ${t.impact}`;
  const why = t.paged ? `${t.by} was paged and began ${t.picked}` : `${t.approvalWait ? "It waited for your approval. " : ""}${t.by} took it ${t.picked}`;
  return `${who[0].toUpperCase()}${who.slice(1)}. ${why}, solved ${t.solved}.${!t.donor ? "" : ["Outside desk", "Outside night line"].includes(t.by) ? " An outside firm opened donor records for this." : " Touches donor records."}`;
}

export function Tickets({ r, site, setSite }: { r: Review; site: string; setSite: (s: string) => void }) {
  const [all, setAll] = useState(false);
  const mine = r.tickets.filter((t) => !site || t.site === site);
  const shown = all ? mine : mine.slice(0, 6);
  return (
    <section id="tickets">
      <h2>The tickets that cost most</h2>
      <label className="inline"><span>Site</span><select value={site} onChange={(e) => setSite(e.target.value)}>
        <option value="">All sites</option>{r.sites.map((s) => <option key={s.site}>{s.site}</option>)}</select></label>
      <ul className="tickets">{shown.map((t) => (
        <li key={t.id}><div className="saved"><b>{hours(t.lost)}</b><small>{t.lost !== t.today ? `was ${hours(t.today)}` : "lost"}</small></div>
          <div className="what"><b>{t.what}</b> <small>{t.id}, {t.site}, opened {t.opened}</small><p>{story(t)}</p></div></li>))}</ul>
      {mine.length === 0 && <p>No ticket from this site.</p>}
      {mine.length > 6 && <button onClick={() => setAll(!all)}>{all ? "Show the first 6" : `Show all ${count(mine.length, "ticket")}`}</button>}
      <p className="hint">Times are in the time of the site.</p>
    </section>
  );
}
