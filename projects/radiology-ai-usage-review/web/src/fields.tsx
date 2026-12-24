import { useEffect, useState } from "react";
import { dayFromInput, inputFromDay } from "./core/dates";

interface NumberProps {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  hideLabel?: boolean;
  onChange: (v: number) => void;
}

/** Keeps what is typed, and passes on only a number inside the limits. */
export function NumberField({ label, value, min, max, step = 1, hideLabel, onChange }: NumberProps) {
  const [draft, setDraft] = useState(String(value));
  useEffect(() => setDraft((d) => (Number(d) === value && d !== "" ? d : String(value))), [value]);
  const n = Number(draft), ok = draft.trim() !== "" && n >= min && n <= max && Math.abs(n / step - Math.round(n / step)) < 1e-6;
  return (
    <label className="field">
      <span className={hideLabel ? "sr" : ""}>{label}</span>
      <input type="number" inputMode="decimal" min={min} max={max} step={step} value={draft} aria-invalid={!ok}
        onChange={(e) => {
          setDraft(e.target.value);
          const v = Number(e.target.value);
          if (e.target.value.trim() !== "" && v >= min && v <= max && Math.abs(v / step - Math.round(v / step)) < 1e-6) onChange(v);
        }}
        onBlur={() => setDraft(String(value))} />
      {!ok && <em className="hint bad">{min} to {max}{step === 1 ? "" : `, steps of ${step}`}</em>}
    </label>
  );
}

export function DateField({ label, value, onChange }: { label: string; value: number | null; onChange: (d: number | null) => void }) {
  const shown = value === null ? "" : inputFromDay(value);
  const [draft, setDraft] = useState(shown);
  useEffect(() => setDraft(shown), [shown]);
  return (
    <label className="field">
      <span>{label}</span>
      <input type="date" min="2000-01-01" max="2099-12-31" value={draft} onBlur={() => setDraft(shown)}
        onChange={(e) => {
          // A year typed by hand passes through 0002, 0020 and 0202 first: keep the draft, but plan only with a whole one.
          setDraft(e.target.value);
          if (e.target.value === "") onChange(null);
          else if (/^20\d\d-/.test(e.target.value)) onChange(dayFromInput(e.target.value));
        }} />
    </label>
  );
}
