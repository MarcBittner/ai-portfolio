import { useState } from "react";
import { call, download, Problem } from "./api";
import { numberOf } from "./RoutineScreen";
import type { Assumptions, Scenario, Store } from "./types";

const FIELDS: [string, string][] = [
  ["name", "Name"], ["open", "Opens"], ["close", "Closes"], ["floor_units", "Units on the sales floor"], ["cartons", "Cartons per truck"],
  ["truck_time", "Truck arrives"], ["truck_days", "Truck days a week (weekdays)"], ["orders_weekday", "Online orders, weekday"],
  ["orders_weekend", "Online orders, weekend day"], ["sold_weekday", "Units sold, weekday"], ["sold_weekend", "Units sold, weekend day"],
  ["stockroom_extra_pct", "Extra time for a far stockroom, %"], ["handhelds", "Handhelds"], ["wage", "Cost of an hour, $"],
  ["floor_quiet", "Floor minimum, quiet hours"], ["floor_busy", "Floor minimum, busy hours"], ["busy_from", "Busy from"], ["busy_to", "Busy to"],
  ["earliest_start", "Earliest start allowed here"], ["shift_notice_days", "Days of notice for a shift change"],
  ["carrier_am", "First carrier collects"], ["carrier_pm", "Last carrier collects"], ["drift", "Accuracy points lost per day without a count"],
];
const MONEY: [string, string][] = [
  ["accuracy_after_count", "Stock accuracy right after a count, %"], ["shorts_per_point", "Short orders per 100, for each point of error"],
  ["cost_per_short", "Cost of a short order, $"], ["lost_sale_share", "Share of missing units that lose a sale"],
  ["margin_per_unit", "Margin on a unit, $"], ["handheld_week", "A handheld, $ a week"], ["handheld_days", "Days to get a handheld"],
  ["training_week", "Training one person, $ a week"], ["training_days", "Days to train"], ["truck_slot_each", "Another truck slot, $ a truck"],
  ["truck_slot_days", "Days to move a truck slot"], ["change_hurdle", "What a change must earn, $ a week"],
];

export function StoresScreen({ scenario, apply }: { scenario: Scenario; apply: (s: Scenario) => Promise<void> }) {
  const [stores, setStores] = useState<Store[]>(scenario.stores);
  const [money, setMoney] = useState<Assumptions>(scenario.assumptions);
  const [at, setAt] = useState(0);
  const [paste, setPaste] = useState("");
  const [problems, setProblems] = useState<string[]>([]);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const store = stores[at];
  const set = (field: string, value: string | number) => setStores(stores.map((s, i) => (i === at ? { ...s, [field]: value } as Store : s)));

  const guard = async (job: () => Promise<void>) => {
    setBusy(true);
    setProblems([]);
    setNote("");
    try {
      await job();
    } catch (e) {
      setProblems(e instanceof Problem ? e.lines : [String(e)]);
    }
    setBusy(false);
  };
  const read = (text: string) => guard(async () => {
    const next = await call<Store[]>("/api/stores/import", text);
    setStores(next);
    setAt(0);
    setPaste("");
    setNote(`${next.length} ${next.length === 1 ? "store" : "stores"} read. Press Check all stores again to use them.`);
  });

  return (
    <>
      <h1>The stores and what a mistake costs</h1>
      <p className="lead">Change one store here, or replace all of them: download the list, edit it in a spreadsheet, and bring it back.</p>

      <h2>Your own stores</h2>
      <div className="actions">
        <button disabled={busy} onClick={() => guard(async () => download("stores.csv", await call<string>("/api/stores/export", stores)))}>
          Download store list</button>
        <label className="file">Upload store list<input type="file" accept=".csv,.txt,.tsv" onChange={async (e) => {
          const input = e.target;
          const file = input.files?.[0];
          if (file) await read(await file.text());
          input.value = "";
        }} /></label>
      </div>
      <label className="limit">Or paste rows with their header line<textarea rows={3} value={paste} onChange={(e) => setPaste(e.target.value)} /></label>
      <button disabled={!paste.trim() || busy} onClick={() => read(paste)}>Read pasted rows</button>
      {note && <p className="note" role="status">{note}</p>}

      <h2>One store</h2>
      <label className="limit">Store to edit<select value={at} onChange={(e) => setAt(Number(e.target.value))}>
        {stores.map((s, i) => <option key={i} value={i}>{s.name}</option>)}</select></label>
      <div className="form">
        {FIELDS.map(([id, label]) => {
          const number = typeof scenario.stores[0][id] === "number";
          const v = store[id];
          return <label key={id}>{label}<input type={number ? "number" : "text"} step="any" value={Number.isNaN(v) ? "" : v}
            onChange={(e) => set(id, number ? numberOf(e.target.value) : e.target.value)} /></label>;
        })}
        {[["roster_weekday", "Weekday roster"], ["roster_weekend", "Weekend roster"]].map(([id, label]) => (
          <label key={id} className="full">{label}: lead, trained or associate, then the shift
            <textarea rows={3} value={store[id]} onChange={(e) => set(id, e.target.value)} /></label>
        ))}
      </div>

      <h2>Money and lead times, all stores</h2>
      <div className="form">
        {MONEY.map(([id, label]) => (
          <label key={id}>{label}<input type="number" step="any" value={Number.isNaN(money[id]) ? "" : money[id]}
            onChange={(e) => setMoney({ ...money, [id]: numberOf(e.target.value) })} /></label>
        ))}
      </div>
      {problems.length > 0 && <div className="alert" role="alert">{problems.map((p) => <p key={p}>{p}</p>)}</div>}
      <div className="actions"><button className="main" disabled={busy}
        onClick={() => guard(() => apply({ ...scenario, stores, assumptions: money }))}>Check all stores again</button></div>
    </>
  );
}
