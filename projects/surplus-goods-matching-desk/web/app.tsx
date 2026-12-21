import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { audit, impact, inventory, Plan, shipments } from "../src/allocate.ts";
import type { Lot } from "../src/compliance.ts";
import type { Note } from "../src/explain.ts";

type State = {
  today: string;
  lots: Lot[];
  inventory: Awaited<ReturnType<typeof inventory>>;
  shipments: Awaited<ReturnType<typeof shipments>>;
  impact: Awaited<ReturnType<typeof impact>>;
  audit: Awaited<ReturnType<typeof audit>>;
};
type Found = { filter: Record<string, unknown>; source: string; lot_ids: string[] };
type Proposal = { plan: Plan; note: Note };
type Result = { ok: boolean; why: string; state: State };

const money = (c: number) => `$${Math.round(c / 100).toLocaleString("en-US")}`;
const num = (n: number) => n.toLocaleString("en-US");
const post = async <T,>(url: string, body: unknown): Promise<T> =>
  (await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) })).json();

const SAMPLES = ["chilled yogurt or milk in New Jersey", "salad kits in NYC expiring within 7 days", "hand soap from Newark", "cleaning products"];

function App() {
  const [s, setS] = useState<State | null>(null);
  const [text, setText] = useState(SAMPLES[0]);
  const [found, setFound] = useState<Found | null>(null);
  const [busy, setBusy] = useState("");
  const [prop, setProp] = useState<Proposal | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; why: string } | null>(null);
  const [force, setForce] = useState({ charity: "c3", units: 2000 });
  useEffect(() => void fetch("/api/state").then((r) => r.json()).then(setS), []);
  if (!s) return <p>Loading…</p>;

  const search = async (t: string) => {
    setText(t);
    setBusy("Reading the request…");
    setFound(await post<Found>("/api/search", { text: t }));
    setBusy("");
  };
  const match = async (lotId: string) => {
    setBusy("Checking every charity…");
    setMsg(null);
    setProp(await post<Proposal>("/api/plan", { lot_id: lotId }));
    setBusy("");
  };
  const act = async (url: string, body: unknown, refresh?: string) => {
    const r = await post<Result>(url, body);
    setS(r.state);
    setMsg({ ok: r.ok, why: r.why });
    if (refresh) setProp(await post<Proposal>("/api/plan", { lot_id: refresh, model: false }));
  };
  const lotName = (id: string) => s.lots.find((l) => l.id === id)?.item ?? id;
  const shown = found ? s.lots.filter((l) => found.lot_ids.includes(l.id)) : s.lots;
  const t = s.impact.total;

  return (
    <>
      <h1>Surplus goods matching desk</h1>
      <p className="small">
        Brands list surplus stock. The desk finds charities that can lawfully and practically take it, splits the lot, and tracks it to delivery. Today is {s.today}. All data is made up.
      </p>

      <section>
        <h2>1. Describe what you need to place</h2>
        <div className="card">
          <div className="row">
            <input id="ask" value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === "Enter" && search(text)} style={{ flex: 1, minWidth: 260, font: "inherit", padding: 8 }} />
            <button className="primary" id="search" onClick={() => search(text)}>Find lots</button>
          </div>
          <div className="row" style={{ marginTop: 8 }}>
            {SAMPLES.map((x) => <button key={x} onClick={() => search(x)}>{x}</button>)}
          </div>
          {busy && <p className="small">{busy}</p>}
          {found && <p className="small" id="parsed">Read as <code>{JSON.stringify(found.filter)}</code> by {found.source}. {found.lot_ids.length} lot(s) match.</p>}
        </div>
      </section>

      <section>
        <h2>2. Pick a lot to place</h2>
        <div className="card scroll">
          <table>
            <thead><tr><th>Lot</th><th>Item</th><th>Where</th><th>Left</th><th>Expires</th><th></th></tr></thead>
            <tbody>
              {shown.map((l) => (
                <tr key={l.id} className={prop?.plan.lot.id === l.id ? "sel" : ""}>
                  <td>{l.id}</td>
                  <td>{l.item} <span className="small">({l.category}{l.needs_cold ? ", chilled" : ""}{l.hazmat ? ", hazardous" : ""})</span></td>
                  <td>{l.region}</td>
                  <td>{num(l.remaining)} / {num(l.units)}</td>
                  <td>{l.expires}</td>
                  <td><button data-lot={l.id} disabled={l.remaining === 0} onClick={() => match(l.id)}>Match</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {prop && (
        <section>
          <h2>3. Proposed split of {prop.plan.lot.item}</h2>
          <div className="card">
            <div className="panel" id="note">{prop.note.text}<div className="small">Written by: {prop.note.source}</div></div>
            <div className="scroll">
              <table>
                <thead><tr><th>Charity</th><th>Units</th><th>Pallets</th><th>Delivery</th><th>Checks</th><th></th></tr></thead>
                <tbody>
                  {prop.plan.lines.map((l) => (
                    <tr key={l.charity_id}>
                      <td>{l.charity}<div className="small">{l.miles} miles</div></td>
                      <td>{num(l.units)}</td>
                      <td>{l.pallets}</td>
                      <td>{l.delivery}</td>
                      <td className="small">
                        {l.checks.map((c) => <div key={c.id} className={c.ok ? "ok" : "bad"}>{c.ok ? "✓" : "✗"} {c.id.replace("_", " ")}: {c.detail}</div>)}
                      </td>
                      <td>
                        <button className="primary" data-approve={l.charity_id} onClick={() => act("/api/approve", { lot_id: prop.plan.lot.id, charity_id: l.charity_id, units: l.units }, prop.plan.lot.id)}>Approve</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {prop.plan.unplaced > 0 && <p className="small">{num(prop.plan.unplaced)} units have no eligible home.</p>}
            <h3>Ruled out</h3>
            <table>
              <tbody>
                {prop.plan.excluded.map((e) => <tr key={e.charity_id}><td>{e.charity}</td><td className="small bad">{e.why.join("; ")}</td></tr>)}
              </tbody>
            </table>
            <h3>Try to override the checks</h3>
            <div className="row">
              <select id="force-charity" value={force.charity} onChange={(e) => setForce({ ...force, charity: e.target.value })}>
                {[...prop.plan.lines.map((l) => [l.charity_id, l.charity]), ...prop.plan.excluded.map((e) => [e.charity_id, e.charity])].map(([id, n]) => <option key={id} value={id}>{n}</option>)}
              </select>
              <input id="force-units" type="number" value={force.units} onChange={(e) => setForce({ ...force, units: Number(e.target.value) })} style={{ width: 100, font: "inherit", padding: 6 }} />
              <button id="force" onClick={() => act("/api/approve", { lot_id: prop.plan.lot.id, charity_id: force.charity, units: force.units }, prop.plan.lot.id)}>Approve anyway</button>
            </div>
          </div>
        </section>
      )}
      {msg && <div id="msg" className={"verdict " + (msg.ok ? "ok" : "bad")}>{msg.ok ? "Approved: " : "Refused: "}{msg.why}</div>}

      <section>
        <h2>4. Shipments</h2>
        <div className="card scroll">
          {s.shipments.length === 0 ? (
            <p className="small">Nothing approved yet.</p>
          ) : (
            <table>
              <thead><tr><th>#</th><th>Goods</th><th>To</th><th>Units</th><th>Delivery</th><th>Status</th><th></th></tr></thead>
              <tbody>
                {s.shipments.map((x) => (
                  <tr key={x.id}>
                    <td>{x.id}</td><td>{lotName(x.lot_id)}</td><td>{x.charity}</td><td>{num(x.units)}</td><td>{x.delivery}</td><td>{x.status.replace("_", " ")}</td>
                    <td><button disabled={x.status === "delivered"} data-advance={x.id} onClick={() => act("/api/advance", { id: x.id })}>Advance</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>

      <section>
        <h2>5. Impact report</h2>
        <div className="card">
          <div className="stats">
            <div className="stat">Units placed<b id="units">{num(t.units)}</b></div>
            <div className="stat">Meals<b id="meals">{num(t.meals)}</b></div>
            <div className="stat">Retail value<b>{money(t.value_cents)}</b></div>
            <div className="stat">Delivered<b>{num(t.delivered)}</b></div>
            <div className="stat">Charities served<b>{t.charities}</b></div>
          </div>
          <p className="small">
            Stock check: {num(s.inventory.units)} units listed, {num(s.inventory.remaining)} unplaced, {num(s.inventory.allocated)} allocated.{" "}
            {s.inventory.units - s.inventory.remaining === s.inventory.allocated ? "They add up." : "They do not add up."}
          </p>
          <table>
            <tbody>
              {s.impact.by_charity.map((c) => <tr key={c.charity}><td>{c.charity}</td><td>{num(c.units)} units</td><td>{c.pallets} pallets</td><td>{num(c.meals)} meals</td></tr>)}
            </tbody>
          </table>
        </div>
        <h3>Audit trail</h3>
        <table>
          <tbody>
            {s.audit.map((a) => <tr key={a.seq}><td>{a.actor}</td><td>{a.event}</td><td className="small">{a.detail}</td></tr>)}
          </tbody>
        </table>
        <p>
          <button onClick={async () => { setS(await post<State>("/api/reset", {})); setProp(null); setFound(null); setMsg(null); }}>Reset demo data</button>
        </p>
      </section>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
