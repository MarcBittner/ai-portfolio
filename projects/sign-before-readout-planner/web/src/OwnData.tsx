import { useState } from "react";
import { MILESTONES, faults, type Inputs } from "./model";
import { fromCsv, toCsv } from "./table";

export function OwnData({ x, monday, onUse }: { x: Inputs; monday: string; onUse: (x: Inputs) => void }) {
  const [dates, setDates] = useState(x.dates);
  const [price, setPrice] = useState(String(x.seatPrice));
  const [seats, setSeats] = useState(x.seats);
  const [csv, setCsv] = useState(() => toCsv(x.systems));
  const [errors, setErrors] = useState<string[]>([]);
  const use = () => {
    const { systems, errors: bad } = fromCsv(csv);
    const cost = price.replace(/[$,\s]/g, "");
    const next = { ...x, dates, seats, seatPrice: cost === "" ? NaN : Number(cost), systems, forced: {} };
    const all = bad.length ? bad : faults(next, monday);
    setErrors(all);
    if (!all.length) onUse(next);
  };
  const download = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    a.download = "systems.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  const file = async (f?: File) => {
    if (!f) return;
    if (f.size > 200_000) return setErrors(["This file is larger than 200 KB. Choose a CSV file with one line for each system."]);
    setCsv(await f.text());
    setErrors([]);
  };
  return (
    <div className="own">
      <div className="fields">
        {MILESTONES.map(([id, label]) => (
          <label key={id}>{label}<input type="date" value={dates[id]} onChange={(e) => setDates({ ...dates, [id]: e.target.value })} /></label>
        ))}
        <label>Validation leads
          <select value={seats} onChange={(e) => setSeats(Number(e.target.value))}>{[1, 2, 3].map((n) => <option key={n}>{n}</option>)}</select>
        </label>
        <label>One more lead, cost for the whole plan ($)<input inputMode="decimal" maxLength={14} value={price} onChange={(e) => setPrice(e.target.value)} /></label>
      </div>
      <label className="block">Systems, one line each. Paste from a spreadsheet or edit here.
        <textarea rows={8} spellCheck={false} value={csv} onChange={(e) => setCsv(e.target.value)} />
      </label>
      {errors.length > 0 && (
        <ul className="errors" role="alert">
          {errors.slice(0, 8).map((e, i) => <li key={i}>{e}</li>)}
          {errors.length > 8 && <li>And {errors.length - 8} more.</li>}
        </ul>
      )}
      <div className="buttons">
        <button className="main" onClick={use}>Plan with this list</button>
        <label className="file">Choose a CSV file<input type="file" accept=".csv,.txt,text/csv" onChange={(e) => { void file(e.target.files?.[0]); e.target.value = ""; }} /></label>
        <button onClick={download}>Save the list as CSV</button>
      </div>
    </div>
  );
}
