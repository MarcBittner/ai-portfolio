import { useState } from "react";
import type { Apply, Plan, Workspace } from "./types";
import { num } from "./view";

export function DataTab({ ws, plan, apply }: { ws: Workspace; plan: Plan; apply: Apply }) {
  const s = ws.settings;
  const [text, setText] = useState(ws.export);
  const [note, setNote] = useState("");
  const known = plan.data.hosts.map((host) => s.hosts.find((h) => h.host === host) ?? { host, label: host.slice(0, 40), visit_value: 0.05, sells: false });
  const [form, setForm] = useState({
    brand: s.brand_terms.join(", "), citation: String(s.citation_value), hour: String(s.hour_cost), small: String(s.small_value),
    hosts: known.map((h) => ({ ...h, visit_value: String(h.visit_value) })),
  });
  const host = (i: number, change: Partial<(typeof form.hosts)[0]>) => setForm({ ...form, hosts: form.hosts.map((h, j) => (j === i ? { ...h, ...change } : h)) });

  return (
    <div className="results">
      <section className="card">
        <h2>Search export</h2>
        <p>One row per query and page for 28 days, from Search Console. Needs <code>query, page, clicks, impressions, position</code>.
          Add <code>clicks_prev</code> for the 28 days before, and <code>ai_overview, chatgpt, perplexity, gemini</code> with
          <code> us</code>, <code>others</code> or <code>none</code> for who each AI answer cites.</p>
        <p>In use: {num(plan.data.rows)} rows, {num(plan.data.clicks)} clicks, of which {num(plan.data.brand_clicks)} are branded.</p>
        {plan.notes.map((n) => <p key={n} className="warn">{n}</p>)}
        <label>Choose a file<input type="file" accept=".csv,.tsv,.txt,text/csv" onChange={(e) => {
          const file = e.target.files?.[0];
          if (!file) return;
          if (file.size > 1_500_000) return setNote("That file is over 1.5 MB. Keep only the pages on the list.");
          file.text().then((t) => { setText(t); setNote(`${file.name} is loaded. Press “Use this export”.`); }, () => setNote("The file could not be read."));
        }} /></label>
        {note && <p>{note}</p>}
        <label>Or paste it<textarea className="mono" rows={12} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} /></label>
        <button disabled={text === ws.export} onClick={() => void apply((w) => ({ ...w, export: text }))}>Use this export</button>
        {ws.requests.length > 0 && <p>Your own export needs your own requests.{" "}
          <button className="link" onClick={() => void apply((w) => ({ ...w, requests: [] }))}>Take all {ws.requests.length} requests off the list</button></p>}
      </section>
      <section className="card">
        <h2>Rules</h2>
        <form className="fields" onSubmit={(e) => {
          e.preventDefault();
          void apply((w) => ({ ...w, settings: {
            ...w.settings, brand_terms: form.brand.split(",").map((t) => t.trim()).filter(Boolean), citation_value: Number(form.citation) || 0,
            hour_cost: Number(form.hour) || 0, small_value: Number(form.small) || 0,
            hosts: form.hosts.map((h) => ({ ...h, visit_value: Number(h.visit_value) || 0 })),
          } }));
        }}>
          <label className="wide">Branded terms: our own name as people type it, with commas between<input value={form.brand} onChange={(e) => setForm({ ...form, brand: e.target.value })} /></label>
          {form.hosts.map((h, i) => (
            <fieldset key={h.host} className="wide">
              <legend>{h.host}</legend>
              <label>Dollars a visit is worth<input type="number" min={0} max={10000} step="any" required value={h.visit_value} onChange={(e) => host(i, { visit_value: e.target.value })} /></label>
              <label className="check"><input type="checkbox" checked={h.sells} onChange={(e) => host(i, { sells: e.target.checked })} /> Sells products, so the strict claims rules apply</label>
            </fieldset>
          ))}
          <label>Dollars per 1,000 AI answer views that cite us<input type="number" min={0} max={1000} step="any" required value={form.citation} onChange={(e) => setForm({ ...form, citation: e.target.value })} /></label>
          <label>Dollars an hour of work costs<input type="number" min={0} max={1000} step="any" required value={form.hour} onChange={(e) => setForm({ ...form, hour: e.target.value })} /></label>
          <label>Batch work worth less than, dollars a month<input type="number" min={0} max={1000000} step="any" required value={form.small} onChange={(e) => setForm({ ...form, small: e.target.value })} /></label>
          <div className="row wide"><button>Apply rules</button></div>
        </form>
        <h3>Fixed in the code</h3>
        <ul>
          <li>Work must pay for its hours within 12 months, if the gain holds that long.</li>
          <li>Each development ticket adds 2 hours for testing and release, each content ticket 1 hour. Batches share them.</li>
          <li>Pages may be merged only if they share at least 40% of their views.</li>
          <li>One change per page a month, so each can be measured.</li>
          <li>Normal click rates come from your own non-branded searches. Where they are thin, a starting curve fills in: 28% at
            position 1, 10% at 3, 1.9% at 10.</li>
          <li>Starting guess for AI Overviews: 55% of the usual clicks are left when others are cited, 80% when we are. Your own
            searches correct it.</li>
        </ul>
      </section>
    </div>
  );
}
