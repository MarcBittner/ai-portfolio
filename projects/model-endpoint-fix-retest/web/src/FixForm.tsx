import { useState } from "react";
import type { Ask, Fix } from "./types";
import { DETAILS, count, customers, whole } from "./view";

interface Props { ask: Ask; change: (a: Partial<Ask>) => void }

export function FixForm({ ask, change }: Props) {
  const fix = (part: Partial<Fix>) => change({ fix: { ...ask.fix, ...part } });
  const [calls, setCalls] = useState(ask.customers.join(", "));
  const total = ask.fix.per_day * ask.fix.keys * ask.fix.days;
  return (
    <section>
      <h2>What did the client change?</h2>
      <fieldset>
        <legend>The endpoint now returns</legend>
        <div className="row">{DETAILS.map(([d, label]) => (
          <button key={d} className="pick" aria-pressed={ask.fix.detail === d} onClick={() => fix({ detail: d })}>{label}</button>
        ))}</div>
      </fieldset>
      <div className="fields">
        <Num label="Calls a key may make per day" value={ask.fix.per_day} most={1_000_000} set={(per_day) => fix({ per_day })} />
        <Num label="Keys one party can get" value={ask.fix.keys} most={1000} set={(keys) => fix({ keys })} />
        <Num label="Days until somebody notices" value={ask.fix.days} most={365} set={(days) => fix({ days })} />
        <p>One party can ask <b>{count(total)}</b> questions.</p>
      </div>
      <label className="check"><input type="checkbox" checked={ask.fix.careful} onChange={(e) => fix({ careful: e.target.checked })} />
        Retrained carefully, so that the model cannot learn single rows by heart</label>
      <details>
        <summary>The agreed bar and the honest customers</summary>
        <div className="fields">
          <label>A copy counts as stolen from <select value={ask.bar.theft} onChange={(e) => change({ bar: { ...ask.bar, theft: Number(e.target.value) } })}>
            {[80, 85, 90, 95, 98].map((n) => <option key={n} value={n}>{n}% same answers</option>)}</select></label>
          <label>Training data counts as leaked from <select value={ask.bar.leak} onChange={(e) => change({ bar: { ...ask.bar, leak: Number(e.target.value) } })}>
            {[55, 60, 65, 70].map((n) => <option key={n} value={n}>AUC 0.{n}</option>)}</select></label>
          <label>Calls a day of each honest customer
            <input value={calls} aria-invalid={!customers(calls)} onChange={(e) => {
              setCalls(e.target.value);
              const got = customers(e.target.value);
              if (got) change({ customers: got });
            }} />
            {!customers(calls) && <span className="hint">Whole numbers with commas, for example 12, 40, 85. The last good list is still in use.</span>}
          </label>
        </div>
      </details>
    </section>
  );
}

function Num({ label, value, most, set }: { label: string; value: number; most: number; set: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  const bad = whole(text, most) === null;
  return (
    <label>{label}
      <input inputMode="numeric" value={text} aria-invalid={bad} onChange={(e) => {
        setText(e.target.value);
        const n = whole(e.target.value, most);
        if (n !== null) set(n);
      }} />
      {bad && <span className="hint">A whole number from 1 to {count(most)}. Still using {count(value)}.</span>}
    </label>
  );
}
