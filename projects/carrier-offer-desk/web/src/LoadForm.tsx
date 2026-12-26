import { useEffect, useState } from "react";
import type { Load, State } from "./types";
import { fromField, toField } from "./view";

const NUMBERS: [keyof Load, string, number, number][] = [
  ["miles", "Miles", 1, 4000], ["customer_pays", "Customer pays, $", 100, 60000], ["margin_pct", "Margin to keep, %", 0, 60],
  ["miss_cost", "A missed pickup costs, $", 100, 99999], ["minutes_per_call", "Minutes per call", 5, 240],
];
const TIMES: [keyof Load, string][] = [["start", "First call at"], ["cover_by", "Cover by"], ["pickup", "Pickup at"]];

export function LoadForm({ state, busy, save }: { state: State; busy: boolean; save: (s: State) => Promise<boolean> }) {
  const [form, setForm] = useState<Record<string, string>>({});
  const [log, setLog] = useState(state.log);
  const [saved, setSaved] = useState(false);
  useEffect(() => {
    const l = state.load;
    setForm({ lane: l.lane, freight: l.freight, ...Object.fromEntries(NUMBERS.map(([k]) => [k, String(l[k])])), ...Object.fromEntries(TIMES.map(([k]) => [k, toField(l[k] as number)])) });
    setLog(state.log);
  }, [state.load, state.log]);
  const set = (k: string) => (e: { target: { value: string } }) => { setSaved(false); setForm({ ...form, [k]: e.target.value }); };
  const submit = async (clear: boolean) => {
    const load = { lane: form.lane.trim(), freight: form.freight,
      ...Object.fromEntries(NUMBERS.map(([k]) => [k, Number(form[k])])), ...Object.fromEntries(TIMES.map(([k]) => [k, fromField(form[k])])) } as unknown as Load;
    setSaved(await save({ load, log, replies: clear ? [] : state.replies }));
  };
  return (
    <details><summary>Change the load and the offer log</summary>
      <form onSubmit={(e) => { e.preventDefault(); void submit((e.nativeEvent as SubmitEvent).submitter?.getAttribute("value") === "clear"); }}>
        <label>Lane<input required maxLength={80} value={form.lane ?? ""} onChange={set("lane")} /></label>
        <label>Freight<input maxLength={120} value={form.freight ?? ""} onChange={set("freight")} /></label>
        <div className="row">
          {TIMES.map(([k, n]) => <label key={k}>{n}<input type="time" required value={form[k] ?? ""} onChange={set(k)} /></label>)}
          {NUMBERS.map(([k, n, min, max]) => <label key={k}>{n}<input type="number" required step="1" min={min} max={max} value={form[k] ?? ""} onChange={set(k)} /></label>)}
        </div>
        <label>Past offers on this lane: a rate, then yes, no or no truck
          <textarea rows={7} maxLength={12000} value={log} onChange={(e) => { setSaved(false); setLog(e.target.value); }} /></label>
        <p className="small">Refused offers matter as much as taken ones. With a lane or a log of your own, the sample carriers stop answering and you paste the replies.</p>
        <div className="row"><button disabled={busy} value="keep">Save and keep the replies</button><button disabled={busy} value="clear">Save and clear the replies</button></div>
        {saved && <p className="small" role="status">Saved. The advice above is worked out again.</p>}
      </form>
    </details>
  );
}
