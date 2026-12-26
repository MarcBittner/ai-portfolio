import { useState } from "react";
import { SEVERITIES, clock, type Desk, type Log, type Severity } from "./model";
import { deskFaults, fromCsv, toCsv } from "./table";

const minutes = (v: string) => { const [h, m] = v.split(":").map(Number); return v ? h * 60 + m : NaN; };
const text = (v: number, k = 1) => (Number.isNaN(v) ? "" : String(Number((v * k).toFixed(4))));

/** Keeps what was typed, so that an empty or half-typed number does not jump. */
function Num({ label, value, onChange, k = 1 }: { label: string; value: number; k?: number; onChange: (v: number) => void }) {
  const [raw, setRaw] = useState(text(value, k));
  return <label>{label}<input inputMode="decimal" maxLength={9} value={raw} onChange={(e) => { setRaw(e.target.value); onChange(/^\d+(\.\d+)?$/.test(e.target.value.trim()) ? Number(e.target.value) / k : NaN); }} /></label>;
}
const Time = ({ value, onChange }: { value: number; onChange: (v: number) => void }) => (
  <label>Starts, local time<input type="time" value={Number.isNaN(value) ? "" : clock(value)} onChange={(e) => onChange(minutes(e.target.value))} /></label>
);
const Errors = ({ list }: { list: string[] }) => list.length === 0 ? null : (
  <ul className="errors" role="alert">{list.slice(0, 8).map((e, i) => <li key={i}>{e}</li>)}{list.length > 8 && <li>And {list.length - 8} more.</li>}</ul>
);

export function Roster({ desk, onUse }: { desk: Desk; onUse: (d: Desk) => void }) {
  const [d, setD] = useState(desk);
  const [errors, setErrors] = useState<string[]>([]);
  const swap = <T,>(list: T[], i: number, over: Partial<T>) => list.map((x, j) => (j === i ? { ...x, ...over } : x));
  return (
    <form onSubmit={(e) => { e.preventDefault(); const bad = deskFaults(d); setErrors(bad); if (!bad.length) onUse(d); }}>
      <h3>Sites</h3>
      {d.sites.map((s, i) => (
        <fieldset key={s.name} className="fields"><legend>{s.name}</legend>
          <label>Time zone<input maxLength={50} value={s.zone} onChange={(e) => setD({ ...d, sites: swap(d.sites, i, { zone: e.target.value.trim() }) })} /></label>
          <Num label="One hire, a year ($)" value={s.hireCost} onChange={(v) => setD({ ...d, sites: swap(d.sites, i, { hireCost: v }) })} />
        </fieldset>
      ))}
      <h3>Shifts</h3>
      {d.shifts.map((s, i) => (
        <fieldset key={s.id} className="fields"><legend>{s.name}</legend>
          <Time value={s.start} onChange={(v) => setD({ ...d, shifts: swap(d.shifts, i, { start: v }) })} />
          <Num label="Hours" k={1 / 60} value={s.length} onChange={(v) => setD({ ...d, shifts: swap(d.shifts, i, { length: Math.round(v) }) })} />
          <Num label="People, Monday to Friday" value={s.weekday} onChange={(v) => setD({ ...d, shifts: swap(d.shifts, i, { weekday: v }) })} />
          <Num label="People, weekend" value={s.weekend} onChange={(v) => setD({ ...d, shifts: swap(d.shifts, i, { weekend: v }) })} />
        </fieldset>
      ))}
      <h3>Other work that takes analysts off the queue</h3>
      {d.work.map((w, i) => (
        <fieldset key={w.id} className="fields"><legend>{w.name}, {w.site}</legend>
          <Time value={w.start} onChange={(v) => setD({ ...d, work: swap(d.work, i, { start: v }) })} />
          <Num label="Minutes" value={w.length} onChange={(v) => setD({ ...d, work: swap(d.work, i, { length: v }) })} />
          <Num label="People (0 to drop it)" value={w.people} onChange={(v) => setD({ ...d, work: swap(d.work, i, { people: v }) })} />
        </fieldset>
      ))}
      <h3>Service levels and the agent</h3>
      <div className="fields">
        {SEVERITIES.map((s: Severity) => <Num key={s} label={`${s[0].toUpperCase() + s.slice(1)}: open within (minutes)`} value={d.limits[s]} onChange={(v) => setD({ ...d, limits: { ...d.limits, [s]: v } })} />)}
        {SEVERITIES.map((s: Severity) => <Num key={s + "t"} k={100} label={`${s[0].toUpperCase() + s.slice(1)}: on time (%)`} value={d.target[s]} onChange={(v) => setD({ ...d, target: { ...d.target, [s]: v } })} />)}
        <Num label="Real alerts the agent may close, at most (%)" k={100} value={d.missLimit} onChange={(v) => setD({ ...d, missLimit: v })} />
        <Num label="An analyst checks one closed alert in" value={d.sample} onChange={(v) => setD({ ...d, sample: v })} />
        <Num label="Price for each alert the agent closes ($)" value={d.agentPrice} onChange={(v) => setD({ ...d, agentPrice: v })} />
      </div>
      <Errors list={errors} />
      <button className="main">Replay with this roster</button>
    </form>
  );
}

export function OwnLog({ log, onUse }: { log: Log; onUse: (l: Log) => void }) {
  const [csv, setCsv] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const use = (t: string) => { const r = fromCsv(t); setErrors(r.errors); if (r.log) onUse(r.log); };
  const file = async (f?: File) => {
    if (!f) return;
    if (f.size > 6_000_000) return setErrors(["This file is larger than 6 MB."]);
    use(await f.text());
  };
  const save = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([toCsv(log)], { type: "text/csv" }));
    a.download = "alerts.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  return (
    <>
      <p>One line for each alert: <code>time</code> in UTC, <code>rule</code>, <code>severity</code>, <code>minutes</code> of analyst work, <code>real</code> (yes or no), and
        <code> agent</code> (harmless, escalate or empty). The clocks of the first day are used for the whole log. The log stays in this page and is gone when you close it.</p>
      <textarea aria-label="Alert log" rows={7} spellCheck={false} value={csv} onChange={(e) => setCsv(e.target.value)}
        placeholder={"time,rule,severity,minutes,real,agent\n2026-11-02T04:35Z,Password spray on staff accounts,high,18,no,harmless"} />
      <Errors list={errors} />
      <div className="buttons">
        <button className="main" onClick={() => use(csv)}>Replay this log</button>
        <label className="file">Choose a CSV file<input type="file" accept=".csv,.txt,text/csv" onChange={(e) => { void file(e.target.files?.[0]); e.target.value = ""; }} /></label>
        <button onClick={save}>Save the current log as CSV</button>
      </div>
    </>
  );
}
