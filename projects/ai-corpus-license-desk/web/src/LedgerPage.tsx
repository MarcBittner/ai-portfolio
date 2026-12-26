import { useState } from "react";
import { ACCESS, ACCESS_LABEL, AGREEMENTS, AGREEMENT_LABEL, type Lot } from "./engine";
import { parseLedger, rescope, toCsv } from "./ledger";
import { Check, NumberField, Pick, Scroll } from "./parts";
import type { Desk } from "./state";

export function LedgerPage({ desk, change }: { desk: Desk; change: (p: Partial<Desk>) => void }) {
  const [csv, setCsv] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [said, setSaid] = useState("");
  const set = (id: string, part: Partial<Lot>) => {
    change({ lots: desk.lots.map((l) => (l.id === id ? { ...l, ...part } : l)), counters: {} });
    setSaid("");
  };
  const take = (text: string) => {
    const got = parseLedger(text);
    setErrors(got.errors);
    setSaid("");
    if (got.errors.length) return;
    const offers = desk.offers.map((o) => rescope(o, got.lots));
    const moved = offers.filter((o, i) => o !== desk.offers[i]).length;
    change({ lots: got.lots, offers, counters: {} });
    setSaid(`${got.lots.length} ${got.lots.length === 1 ? "block" : "blocks"} loaded.${moved ? ` ${moved === 1 ? "1 offer" : `${moved} offers`} named blocks that are gone, and now ${moved === 1 ? "asks" : "ask"} for every block.` : ""}`);
  };
  const file = async (f?: File) => {
    if (!f) return;
    if (f.size > 1_000_000) { setErrors(["The file is over 1 MB. Group articles with the same rights into one row."]); return; }
    const text = await f.text();
    setCsv(text);
    take(text);
  };
  return (
    <>
      <section>
        <h2>What you publish, and what the authors signed</h2>
        <p>One row is a block of articles with the same rights. A change here changes each offer's advice and clears your counters.</p>
        <Scroll>
          <table className="ledger cards">
            <thead><tr><th>Block of articles</th><th>Author agreement</th><th>Access</th><th>Articles</th><th>Subscriptions a year, $</th><th>Co-publisher</th><th>Figures</th></tr></thead>
            <tbody>{desk.lots.map((l) => (
              <tr key={l.id}>
                <th scope="row">{l.collection}<small>{l.years}</small></th>
                <td data-label="Author agreement"><Pick label={`Agreement for ${l.collection}, ${l.years}`} value={l.agreement} options={AGREEMENTS.map((a) => [a, AGREEMENT_LABEL[a]] as const)} onChange={(agreement) => set(l.id, { agreement })} /></td>
                <td data-label="Access"><Pick label={`Access for ${l.collection}, ${l.years}`} value={l.access} options={ACCESS.map((a) => [a, ACCESS_LABEL[a]] as const)} onChange={(access) => set(l.id, { access })} /></td>
                <td data-label="Articles"><NumberField bare label={`Articles in ${l.collection}, ${l.years}`} value={l.articles} min={0} max={50_000_000} onChange={(n) => set(l.id, { articles: Math.round(n) })} /></td>
                <td data-label="Subscriptions a year, $"><NumberField bare label={`Subscriptions for ${l.collection}, ${l.years}`} value={l.subscriptionRevenue} min={0} max={10_000_000_000} onChange={(subscriptionRevenue) => set(l.id, { subscriptionRevenue })} /></td>
                <td data-label="Co-publisher">{l.partner ? <Check label={`${l.partner} (${l.partnerShare}%) has agreed`} value={l.partnerConsent} onChange={(partnerConsent) => set(l.id, { partnerConsent })} /> : "None"}</td>
                <td data-label="Figures"><Check label="Some are third-party" value={l.thirdPartyFigures} onChange={(thirdPartyFigures) => set(l.id, { thirdPartyFigures })} /></td>
              </tr>))}
            </tbody>
          </table>
        </Scroll>
      </section>
      <section>
        <h3>Use your own ledger</h3>
        <p>Paste rows from a spreadsheet, or open a CSV file. It is read in your browser and not sent anywhere.</p>
        <div className="row">
          <button onClick={() => { setCsv(toCsv(desk.lots)); setErrors([]); setSaid(""); }}>Show this ledger as CSV</button>
          <label className="file">Open a CSV file <input type="file" accept=".csv,.tsv,.txt,text/csv" onChange={(e) => { void file(e.target.files?.[0]); e.target.value = ""; }} /></label>
        </div>
        <textarea aria-label="Ledger as CSV" rows={8} value={csv} onChange={(e) => setCsv(e.target.value)} spellCheck={false}
          placeholder={"collection,articles,agreement,access\nMy Journal,12500,transfer,subscription"} />
        <p className="hint">Needed columns: collection, articles, agreement ({AGREEMENTS.join(", ")}), access ({ACCESS.join(", ")}).</p>
        <button className="primary" onClick={() => take(csv)}>Load this ledger</button> <span role="status">{said}</span>
        {errors.length > 0 && <div role="alert" className="error"><b>Nothing was loaded.</b><ul>{errors.slice(0, 12).map((e) => <li key={e}>{e}</li>)}</ul>{errors.length > 12 && <p>And {errors.length - 12} more.</p>}</div>}
      </section>
    </>
  );
}
