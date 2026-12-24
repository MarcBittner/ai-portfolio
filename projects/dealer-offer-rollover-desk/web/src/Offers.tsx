import { useEffect, useState } from "react";
import { api } from "./api";
import type { Run } from "./App";
import type { Desk, Numbers, Row } from "./types";
import { costLine, count, dealerLine, FILTERS, firstFilter, list, money, publishable, type FilterId } from "./view";

export function Move({ live, next, name, gone }: { live: Numbers | null; next: Numbers | null; name: keyof Numbers; gone?: boolean }) {
  const a = live?.[name] ?? null, b = next?.[name] ?? null;
  if (a === b) return <span className="same">{money(a) || "none"}</span>;
  return (
    <span className="move">
      {a !== null && <s>{money(a)}</s>}
      {b !== null ? <b className={a === null ? "" : a < b ? "up" : "down"}>{money(b)}</b> : <b className="off">{gone ? "remove" : "none"}</b>}
    </span>
  );
}

export const LABEL = { price: "Price", finance: "Finance / mo", lease: "Lease / mo" };

type Props = {
  desk: Desk; dealer: string; setDealer: (id: string) => void; takeDown: boolean; working: boolean;
  publish: (dealer: string) => void; show: (r: Row) => void; run: Run;
};

export function Offers({ desk, dealer, setDealer, takeDown, working, publish, show, run }: Props) {
  const inScope = desk.rows.filter((r) => !dealer || r.dealer === dealer);
  const [filter, setFilter] = useState<FilterId>(() => firstFilter(inScope));
  const [all, setAll] = useState(false);
  const rows = list(desk.rows, filter, dealer);
  const empty = rows.length === 0;
  useEffect(() => { if (empty) setFilter(firstFilter(inScope)); }, [empty, desk.version, dealer]); // eslint-disable-line
  useEffect(() => { setFilter(firstFilter(inScope)); }, [desk.revision, desk.adDate]); // eslint-disable-line
  const names = new Map(desk.dealers.map((d) => [d.id, d.name.replace(" Averic", "")]));
  const chosen = desk.dealers.find((d) => d.id === dealer);
  const send = publishable(desk, takeDown, dealer).length;
  const shown = all ? rows : rows.slice(0, 25);

  return (
    <div className="offers">
      <section className="sites">
        <h2>Dealer sites</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Dealer</th><th className="n">Too low</th><th className="n">Hold</th><th>Site</th></tr></thead>
            <tbody>
              <tr className={dealer ? "" : "on"}><td colSpan={4}><button className="link" onClick={() => setDealer("")}>All {desk.dealers.length} dealers</button></td></tr>
              {desk.dealers.map((d) => {
                const x = dealerLine(desk, d);
                return (
                  <tr key={d.id} className={d.id === dealer ? "on" : ""}>
                    <td><button className="link" onClick={() => setDealer(d.id)}>{names.get(d.id)}</button><small>{d.region}</small></td>
                    <td className={x.low ? "n bad" : "n zero"}>{x.low}</td><td className={x.held ? "n held" : "n zero"}>{x.held}</td>
                    <td className={`site ${x.tone}`}>{x.site}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section className="queue">
        <h2>{chosen ? `${chosen.name}, ${chosen.city}` : "Live number against today's bulletin"}</h2>
        {chosen && (
          <div className="bar">
            <button disabled={working || send === 0} onClick={() => publish(dealer)}>{send ? `Publish ${send} for this dealer only` : "Nothing cleared here"}</button>
            <label>Next delivery, this demo site
              <select value={chosen.mode} disabled={working} onChange={(e) => { const mode = e.target.value; run(() => api("PUT", `/dealers/${dealer}/mode`, { mode }).then(() => {})); }}>
                <option value="normal">answers normally</option>
                <option value="halfway">saves half, then stops answering once</option>
                <option value="down">is down until you change this</option>
              </select>
            </label>
          </div>
        )}
        <label className="pick">Dealer<select value={dealer} onChange={(e) => setDealer(e.target.value)}><option value="">All {desk.dealers.length} dealers</option>{desk.dealers.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
        <div className="filters" role="group" aria-label="Show">
          {FILTERS.map((f) => {
            const n = inScope.filter(f.test).length;
            return <button key={f.id} aria-pressed={f.id === filter} disabled={!n} onClick={() => { setFilter(f.id); setAll(false); }}>{f.name} <b>{n}</b></button>;
          })}
        </div>
        <p className="hint"><s>Struck out</s> is on the site now, <b>bold</b> is what revision {desk.revision} gives for {desk.adDate}. "Could cost" is the largest of three gaps: price, finance payment times {desk.financeTerm}, lease payment times {desk.leaseTerm}. It stays empty where no right number is known. Press a vehicle to see why.</p>
        <div className="scroll">
          <table className="rows">
            <thead><tr><th>Vehicle</th><th>Price</th><th>Finance / mo</th><th>Lease / mo</th><th className="n">Could cost</th><th>Why</th></tr></thead>
            <tbody>
              {shown.map((r) => (
                <tr key={r.dealer + r.stock} onClick={() => show(r)}>
                  <td><button className="link" onClick={(e) => { e.stopPropagation(); show(r); }}>{r.year} {r.model} {r.trim}</button><small>{names.get(r.dealer)}, {r.stock}</small></td>
                  {(["price", "finance", "lease"] as const).map((k) => <td key={k} data-label={LABEL[k]}><Move live={r.live} next={r.next} name={k} gone={r.state === "Gone"} /></td>)}
                  <td data-label="Could cost" title={costLine(r, desk)} className={r.loss ? "n bad" : "n none"}>{r.loss ? money(r.loss) : ""}</td>
                  <td className="why">{r.job ? <em>{r.job === "unconfirmed" ? "Sent, not confirmed" : "Sending"}</em> : r.holds.length && r.state === "Held" ? r.holds[0].why : r.reason || "Matches the bulletin."}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {rows.length > shown.length && <button className="quiet" onClick={() => setAll(true)}>Show all {count(rows.length, "vehicle")}</button>}
      </section>
    </div>
  );
}
