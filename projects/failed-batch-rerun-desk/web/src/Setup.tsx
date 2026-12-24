import { useEffect, useState } from "react";
import { ReadError, readOthers } from "./core/read";
import { lanesAt } from "./core/run";
import { clock, seconds } from "./core/time";
import type { Setup } from "./core/types";
import { count, records } from "./text";

type Props = { setup: Setup; others: string; start: number; onSetup: (s: Setup, others: string) => void };

function Field({ label, value, read, onSet, hint }: { label: string; value: string; read: (t: string) => number | null; onSet: (n: number) => void; hint: string }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  const bad = read(text) === null;
  return <label className="field"><span>{label}</span><input value={text} aria-invalid={bad} onBlur={() => { if (bad) setText(value); }}
    onChange={(e) => { setText(e.target.value); const n = read(e.target.value); if (n !== null) onSet(n); }} />{bad && <em>{hint}</em>}</label>;
}
const whole = (min: number, max: number) => (t: string) => (/^\d+$/.test(t.trim()) && +t >= min && +t <= max ? +t : null);
const part = (t: string) => (t.trim() && +t >= 0.5 && +t <= 600 ? +t : null);

export function SetupPanel({ setup, others, start, onSetup }: Props) {
  const [text, setText] = useState(others);
  const [error, setError] = useState("");
  useEffect(() => { setText(others); setError(""); }, [others]);
  const set = (more: Partial<Setup>) => onSetup({ ...setup, ...more }, others);
  const time = (t: string) => { const s = seconds(t); return s !== null && s < 86400 ? s : null; };
  const lanes = lanesAt(setup, start);
  return (
    <section>
      <h2>What the account can take</h2>
      <p>At {clock(start)} the plan may keep <b>{count(lanes, "call")}</b> open: a limit of {setup.limit}, less what the other integrations use, less {setup.spare} spare.
        {lanes === 0 && " There is no free slot, so nothing can be sent now."}</p>
      <div className="fields">
        <Field label="Calls the account allows at once" value={String(setup.limit)} read={whole(1, 200)} hint="1 to 200" onSet={(limit) => set({ limit })} />
        <Field label="Slots to keep spare" value={String(setup.spare)} read={whole(0, 100)} hint="0 to 100" onSet={(spare) => set({ spare })} />
        <Field label="Calls at once in the flow today" value={String(setup.naive)} read={whole(1, 200)} hint="1 to 200" onSet={(naive) => set({ naive })} />
        <Field label="Cut-off" value={clock(setup.cutoff)} read={time} hint="A time like 06:25" onSet={(cutoff) => set({ cutoff })} />
        <label className="field"><span>What the cut-off waits for</span><select value={setup.first} onChange={(e) => set({ first: e.target.value })}>
          {Object.keys(setup.seconds).filter((k) => k !== "other").map((k) => <option key={k} value={k}>{records(k)}</option>)}</select></label>
      </div>
      <details><summary>Other integrations and seconds a call</summary>
        <div className="two">
          <div><label htmlFor="others"><b>Other integrations on this account</b></label>
            <p className="note" id="others-help">One a line: name, calls at once, seconds a call, from, to.</p>
            <textarea id="others" aria-describedby="others-help" rows={5} spellCheck={false} value={text} onChange={(e) => {
              setText(e.target.value);
              try { onSetup({ ...setup, others: readOthers(e.target.value) }, e.target.value); setError(""); } catch (x) { setError(x instanceof ReadError ? `Line ${x.line}: ${x.message}` : "This cannot be read."); }
            }} />{error && <p className="bad" role="alert">{error}</p>}</div>
          <div className="fields">{Object.entries(setup.seconds).map(([k, v]) => (
            <Field key={k} label={`Seconds for ${records(k)}`} value={String(v)} read={part} hint="0.5 to 600" onSet={(n) => set({ seconds: { ...setup.seconds, [k]: n } })} />))}</div>
        </div>
      </details>
    </section>
  );
}
