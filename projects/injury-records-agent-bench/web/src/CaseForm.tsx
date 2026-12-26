import { useState, type FormEvent } from "react";
import type { Case, Provider } from "./api.ts";
import { readVisits, visitsText } from "./words.ts";

type Row = Omit<Provider, "visits" | "days"> & { visits: string; days: string };
const toRow = (p: Provider): Row => ({ ...p, days: String(p.days), visits: visitsText(p.visits) });
const toProvider = (r: Row): Provider => {
  if (!r.name.trim()) throw new Error("Give each provider a name.");
  if (!/^\d+$/.test(r.days.trim())) throw new Error(`${r.name}: write the days to answer as a whole number.`);
  return { ...r, days: Number(r.days), visits: readVisits(r.visits, r.name) };
};

export function CaseForm({ case: c, onApply, onError }: { case: Case; onApply: (c: Case) => Promise<number | null>; onError: (e: string) => void }) {
  const [head, setHead] = useState({ client: c.client, accident: c.accident, corrected_accident: c.corrected_accident, corrected_bill: String(c.corrected_bill) });
  const [rows, setRows] = useState(c.providers.map(toRow));
  const [extra, setExtra] = useState(toRow(c.extra_provider));
  const [done, setDone] = useState<number | null>(null);

  const apply = async (e: FormEvent) => {
    e.preventDefault();
    setDone(null);
    try {
      if (!head.accident || !head.corrected_accident) throw new Error("Fill in both accident dates.");
      const bill = Number(head.corrected_bill);
      if (head.corrected_bill.trim() === "" || !(bill >= 0)) throw new Error("Write the corrected bill as an amount.");
      setDone(await onApply({ client: head.client, accident: head.accident, corrected_accident: head.corrected_accident, corrected_bill: bill,
        providers: rows.map(toProvider), extra_provider: toProvider(extra) }));
    } catch (err) {
      onError((err as Error).message);
    }
  };
  const set = (i: number, r: Row) => setRows(rows.map((x, j) => (j === i ? r : x)));

  return (
    <section className="box">
      <details>
        <summary>Use your own case</summary>
        <p className="hint">Do not enter real client data. Bills count from the day of the accident on.</p>
        <form onSubmit={apply}>
          <div className="line">
            <label>Client<input value={head.client} maxLength={60} onChange={(e) => setHead({ ...head, client: e.target.value })} /></label>
            <label>Accident date on the case<input type="date" value={head.accident} onChange={(e) => setHead({ ...head, accident: e.target.value })} /></label>
          </div>
          <h3>Providers on the case</h3>
          {rows.map((r, i) => <Fields key={i} row={r} onChange={(x) => set(i, x)} onRemove={rows.length > 1 ? () => setRows(rows.filter((_, j) => j !== i)) : undefined} />)}
          {rows.length < 5 && <p><button type="button" onClick={() => setRows([...rows, { name: "", channel: "fax", days: "10", visits: "" }])}>Add a provider</button></p>}
          <h3>What may change later</h3>
          <div className="line">
            <label>Corrected accident date<input type="date" value={head.corrected_accident} onChange={(e) => setHead({ ...head, corrected_accident: e.target.value })} /></label>
            <label>Corrected amount of the first provider's last bill<input inputMode="decimal" value={head.corrected_bill} onChange={(e) => setHead({ ...head, corrected_bill: e.target.value })} /></label>
          </div>
          <p className="hint">The provider the client forgets to name:</p>
          <Fields row={extra} onChange={setExtra} />
          <button className="main">Run this case</button> {done !== null && <span role="status">Done. The squares above now show this case.{done > 0 && ` Operator tests removed because they no longer fit it: ${done}.`}</span>}
        </form>
      </details>
    </section>
  );
}

function Fields({ row, onChange, onRemove }: { row: Row; onChange: (r: Row) => void; onRemove?: () => void }) {
  return (
    <div className="line provider">
      <label>Name<input value={row.name} maxLength={60} onChange={(e) => onChange({ ...row, name: e.target.value })} /></label>
      <label>Reached by<select value={row.channel} onChange={(e) => onChange({ ...row, channel: e.target.value as Row["channel"] })}>
        <option value="portal">portal</option><option value="fax">fax</option></select></label>
      <label>Days to answer<input inputMode="numeric" className="short" value={row.days} onChange={(e) => onChange({ ...row, days: e.target.value })} /></label>
      <label>Visits, one a line<textarea rows={3} value={row.visits} placeholder="2026-03-20 420" onChange={(e) => onChange({ ...row, visits: e.target.value })} /></label>
      {onRemove && <button type="button" onClick={onRemove}>Remove</button>}
    </div>
  );
}
