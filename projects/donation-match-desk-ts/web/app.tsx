import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

type Check = { id: string; ok: boolean; text: string };
type Cand = { charityId: number; name: string; city: string; state: string; miles: number; freeLbs: number; score: number; checks: Check[]; eligible: boolean };
type Don = { id: number; brand: string; product: string; category: string; lbs: number; cold_chain: boolean; origin_city: string; expires_on: string; lbs_unallocated: number };
type Alloc = { id: number; name: string; city: string; state: string; lbs: number; status: string };

const api = async (path: string, body?: unknown) => {
  const r = await fetch(path, body === undefined ? undefined : { method: "POST", body: JSON.stringify(body) });
  return { ok: r.ok, data: await r.json() };
};
const n = (x: number) => Math.round(x).toLocaleString("en-US");
const NEXT: Record<string, string> = { planned: "Book truck", booked: "Mark picked up", picked_up: "Mark delivered" };

function App() {
  const [dons, setDons] = useState<Don[]>([]);
  const [sel, setSel] = useState<number | null>(null);
  const [cands, setCands] = useState<Cand[]>([]);
  const [allocs, setAllocs] = useState<Alloc[]>([]);
  const [msg, setMsg] = useState("");
  const [impact, setImpact] = useState<Record<string, any>>({});
  const [q, setQ] = useState("Which charities in Ohio take fresh produce and have cold storage?");
  const [found, setFound] = useState<any>(null);
  const [why, setWhy] = useState<Record<number, any>>({});
  const [busy, setBusy] = useState("");

  const loadDons = async () => setDons((await api("/api/donations")).data);
  const loadImpact = async () => setImpact((await api("/api/impact")).data);
  const loadSel = async (id: number) => {
    setCands((await api(`/api/donations/${id}/matches`)).data);
    setAllocs((await api(`/api/donations/${id}/allocations`)).data);
  };
  useEffect(() => { void loadDons(); void loadImpact(); }, []);
  useEffect(() => { if (sel) { setWhy({}); void loadSel(sel); } }, [sel]);

  const allocate = async () => {
    setBusy("allocate");
    const r = await api(`/api/donations/${sel}/allocate`, {});
    setMsg(r.ok ? `Placed ${n(r.data.placed)} lbs; ${n(r.data.left)} lbs left unplaced.` : r.data.error);
    await Promise.all([loadSel(sel!), loadDons(), loadImpact()]);
    setBusy("");
  };
  const advance = async (id: number) => {
    await api(`/api/allocations/${id}/advance`, {});
    await Promise.all([loadSel(sel!), loadImpact()]);
  };
  const doAsk = async () => { setBusy("ask"); setFound((await api("/api/ask", { q })).data); setBusy(""); };
  const explain = async (c: Cand) => {
    setWhy((w) => ({ ...w, [c.charityId]: { text: "Asking…" } }));
    const r = await api("/api/explain", { donationId: sel, charityId: c.charityId });
    setWhy((w) => ({ ...w, [c.charityId]: r.data }));
  };
  const d = dons.find((x) => x.id === sel);

  return (
    <main>
      <div>
        <section>
          <h2>1. Incoming donations</h2>
          {dons.map((x) => (
            <div key={x.id} className={"don" + (x.id === sel ? " sel" : "")} onClick={() => { setSel(x.id); setMsg(""); }}>
              <b>{x.product}</b>
              <div className="mut">{n(x.lbs)} lbs · {x.category}{x.cold_chain ? " · cold chain" : ""}</div>
              <div className="mut">from {x.origin_city} · expires {x.expires_on} · {n(x.lbs_unallocated)} lbs unplaced</div>
            </div>
          ))}
        </section>
        <section>
          <h2>Impact report</h2>
          <div className="kpi">
            <div><b>{n(impact.delivered_lbs ?? 0)}</b>lbs delivered</div>
            <div><b>${n(impact.delivered_value ?? 0)}</b>product value</div>
            <div><b>{n(impact.charities_reached ?? 0)}</b>charities reached</div>
          </div>
          <p className="mut">{n(impact.in_flight_lbs ?? 0)} lbs in transit · {n(impact.unallocated_lbs ?? 0)} lbs not yet placed. Read live from the database.</p>
        </section>
      </div>
      <div>
        <section>
          <h2>Ask in plain words</h2>
          <div style={{ display: "flex", gap: 8 }}>
            <input value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && doAsk()} aria-label="question" />
            <button onClick={doAsk} disabled={busy === "ask"}>{busy === "ask" ? "Searching…" : "Search"}</button>
          </div>
          {found && (
            <div id="found">
              <p className="mut">
                Read as: {Object.entries(found.filter).map(([k, v]) => `${k}=${v}`).join(", ") || "no filter"} · interpreted by {found.interpretedBy} ({found.label}). Results come from a fixed SQL query; the model never writes SQL.
              </p>
              <table><tbody>
                {found.rows.map((r: any) => (
                  <tr key={r.id}><td>{r.name}</td><td>{r.city}, {r.state}</td><td>{r.cold_storage ? "cold storage" : "dry only"}</td><td>{n(r.free_lbs)} lbs free</td></tr>
                ))}
                {!found.rows.length && <tr><td>No charity matches.</td></tr>}
              </tbody></table>
            </div>
          )}
        </section>
        <section>
          <h2>2. Matches {d ? `for ${d.product}` : ""}</h2>
          {!d && <p className="mut">Pick a donation on the left.</p>}
          {d && (
            <>
              <p className="mut">Charities that take this category within 900 miles. Each is checked for tax status, verification, cold storage, shelf life in transit and free capacity. Ineligible ones are shown last, with the reason.</p>
              <button onClick={allocate} disabled={busy === "allocate" || d.lbs_unallocated <= 0}>3. Allocate {n(d.lbs_unallocated)} lbs</button>
              {msg && <span className="mut" id="msg"> {msg}</span>}
              <table><thead><tr><th>Charity</th><th>Miles</th><th>Score</th><th>Checks</th></tr></thead><tbody>
                {cands.slice(0, 12).map((c) => (
                  <tr key={c.charityId}>
                    <td>{c.name}<div className="mut">{c.city}, {c.state}</div></td>
                    <td>{c.miles}</td><td>{c.score.toFixed(2)}</td>
                    <td>
                      {c.checks.map((k) => <div key={k.id} className={k.ok ? "ok" : "no"}>{k.ok ? "✓" : "✗"} {k.text}</div>)}
                      <button className="ghost" onClick={() => explain(c)}>Explain</button>
                      {why[c.charityId] && <div className="mut">{why[c.charityId].text}{why[c.charityId].by ? ` (${why[c.charityId].by}: ${why[c.charityId].label})` : ""}</div>}
                    </td>
                  </tr>
                ))}
              </tbody></table>
            </>
          )}
        </section>
        {allocs.length > 0 && (
          <section>
            <h2>4. Shipments</h2>
            <table><tbody>
              {allocs.map((a) => (
                <tr key={a.id}>
                  <td>{a.name}<div className="mut">{a.city}, {a.state}</div></td><td>{n(a.lbs)} lbs</td>
                  <td><span className="pill">{a.status.replace("_", " ")}</span></td>
                  <td>{NEXT[a.status] ? <button className="ghost" onClick={() => advance(a.id)}>{NEXT[a.status]}</button> : "done"}</td>
                </tr>
              ))}
            </tbody></table>
          </section>
        )}
      </div>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
