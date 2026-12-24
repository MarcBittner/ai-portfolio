import { useState } from "react";
import { MAX_STORES, readRoster, readStores, rosterCsv, storesCsv } from "./engine/csv";
import { LABOR_FIELDS, MONEY_FIELDS, type StandardField } from "./engine/standards";
import type { Standards, Store } from "./engine/types";
import { download, NumberField } from "./parts";

export function StandardsPage({ std, set }: { std: Standards; set: (s: Standards) => void }) {
  const list = (fields: StandardField[]) => fields.map((f) => (
    <NumberField key={f.key} label={f.label} unit={f.unit} value={std[f.key]} min={f.min} max={f.max} whole={f.whole} onSet={(n) => set({ ...std, [f.key]: n })} />
  ));
  return (
    <>
      <section className="answer"><h1>What the routine takes, and what it costs to skip it.</h1>
        <p>These are invented starting values. Put in your own time studies and loss figures. Every store is worked out again.</p></section>
      <section><h2>Labor standards</h2><div className="grid">{list(LABOR_FIELDS)}</div></section>
      <section><h2>What undone work costs</h2><div className="grid">{list(MONEY_FIELDS)}</div></section>
      <section><h2>Rules that do not change</h2>
        <ul>
          <li>The count must finish before the doors open. A count that cannot finish is not started.</li>
          <li>The morning refill waits for the count. Putting away waits for the delivery to be received.</li>
          <li>Counting and receiving share the store's RFID readers.</li>
          <li>Shifts of six hours or more have an unpaid half-hour meal, taken when the floor is best covered.</li>
          <li>When not everything fits, jobs are protected in this order: open, close, online orders, count, receive, morning refill, afternoon refill, put away, tag check.</li>
          <li>Inside a store's notice period, half the wage of a cancelled hour is still owed. A moved, longer or added shift costs one hour of pay.</li>
        </ul>
      </section>
    </>
  );
}

export function DataPage({ stores, use }: { stores: Store[]; use: (s: Store[]) => void }) {
  return (
    <>
      <section className="answer"><h1>Use your own stores.</h1>
        <p>Paste or open a CSV. Load the current sheet first to see the columns. It is read in this browser and never sent anywhere.</p></section>
      <Sheet title="Roster" hint="Replaces the roster of every store named in the file." file="roster.csv" now={() => rosterCsv(stores)} read={(t) => readRoster(t, stores)} use={use}
        said={(s) => { const n = s.filter((x) => !stores.includes(x)).length; return `Taken. ${n} ${n === 1 ? "roster" : "rosters"} replaced.`; }} />
      <Sheet title="Stores" hint={`Replaces the store list, up to ${MAX_STORES} stores. A store that keeps its name keeps its roster.`} file="stores.csv" now={() => storesCsv(stores)} read={(t) => readStores(t, stores)} use={use}
        said={(s) => { const none = s.filter((x) => !x.shifts.length).length; return `Taken. ${s.length} ${s.length === 1 ? "store" : "stores"}.${none ? ` ${none} without a roster yet: add it above.` : ""}`; }} />
    </>
  );
}

function Sheet({ title, hint, file, now, read, use, said }: {
  title: string; hint: string; file: string; now: () => string; read: (t: string) => { value: Store[] | null; errors: string[] }; use: (s: Store[]) => void; said: (s: Store[]) => string;
}) {
  const [text, setText] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [ok, setOk] = useState("");
  const edit = (t: string) => { setText(t); setErrors([]); setOk(""); };
  const check = () => {
    const r = read(text);
    setErrors(r.errors);
    setOk(r.value ? said(r.value) : "");
    if (r.value) use(r.value);
  };
  const id = title.toLowerCase();
  return (
    <section>
      <h2>{title}</h2>
      <p className="lead">{hint}</p>
      <label htmlFor={id} className="hidden">{title} CSV</label>
      <textarea id={id} rows={9} spellCheck={false} value={text} onChange={(e) => edit(e.target.value)} placeholder="Paste CSV here" />
      <div className="buttons">
        <button onClick={check}>Check and use {id}</button>
        <button className="second" onClick={() => edit(now())}>Load current {id}</button>
        <button className="second" onClick={() => download(file, now(), "text/csv")}>Download current {id}</button>
        <label className="file">Open a file<input type="file" accept=".csv,text/csv,text/plain" onChange={(e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (!f) return;
          if (f.size > 1_000_000) { setErrors(["That file is larger than 1 MB."]); return; }
          f.text().then(edit, () => setErrors(["That file could not be read."]));
        }} /></label>
      </div>
      {ok && <p className="fine" role="status">{ok}</p>}
      {errors.length > 0 && <div className="break" role="alert"><b>Nothing was changed.</b><ul>{errors.slice(0, 12).map((e, i) => <li key={i}>{e}</li>)}</ul>{errors.length > 12 && <p>and {errors.length - 12} more.</p>}</div>}
    </section>
  );
}
