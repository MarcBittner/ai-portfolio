import { useEffect, useId, useState } from "react";
import { isDate } from "./core/dates";

export function NumberField({ label, value, min, max, unit, note, onSave }: { label: string; value: number; min: number; max: number; unit?: string; note?: string; onSave: (n: number) => void }) {
  const id = useId();
  const [text, setText] = useState(String(value));
  const [wrong, setWrong] = useState("");
  useEffect(() => { setText(String(value)); setWrong(""); }, [value]);
  const save = () => {
    const raw = text.replace(/[,$\s]/g, "");
    const n = Number(raw);
    if (!raw || !Number.isFinite(n) || n < min || n > max) { setWrong(`Use ${min.toLocaleString("en-US")} to ${max.toLocaleString("en-US")}.`); return; }
    setWrong("");
    setText(String(n));
    if (n !== value) onSave(n);
  };
  return (
    <div className="field">
      <label htmlFor={id}>{label}{unit && <span className="unit"> {unit}</span>}</label>
      <input id={id} inputMode="decimal" value={text} aria-invalid={!!wrong} onChange={(e) => setText(e.target.value)} onBlur={save} onKeyDown={(e) => e.key === "Enter" && save()} />
      {wrong ? <small className="wrong">{wrong} Still {value.toLocaleString("en-US")}.</small> : note && <small>{note}</small>}
    </div>
  );
}

export function DateField({ label, value, onSave }: { label: string; value: string; onSave: (s: string) => void }) {
  const id = useId();
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  const ok = isDate(text);
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input id={id} type="date" value={text} aria-invalid={!ok} onChange={(e) => { setText(e.target.value); if (isDate(e.target.value)) onSave(e.target.value); }} onBlur={() => !ok && setText(value)} />
    </div>
  );
}
