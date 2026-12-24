import { useEffect, useState } from "react";

type Props = { label: string; value: number; unit?: string; hideLabel?: boolean; whole?: boolean; onChange: (v: number) => void };

/** Passes a value on only when it is a number, so a half-typed field never starts a review. */
export function NumberField({ label, value, unit, hideLabel, whole, onChange }: Props) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText((t) => (t.trim() !== "" && Number(t) === value ? t : String(value))), [value]);
  const ok = (t: string) => t.trim() !== "" && (whole ? Number.isInteger(Number(t)) : Number.isFinite(Number(t)));
  const bad = !ok(text);
  return (
    <label className="field">
      <span className={hideLabel ? "sr" : ""}>{label}</span>
      <span className="with-unit">
        <input inputMode="decimal" value={text} aria-invalid={bad}
          onChange={(e) => {
            setText(e.target.value);
            if (ok(e.target.value)) onChange(Number(e.target.value));
          }}
          onBlur={() => { if (bad) setText(String(value)); }} />
        {unit && <em>{unit}</em>}
      </span>
      {bad && <small role="alert">{whole ? "Whole number only" : "Number only"}. Still using {value}.</small>}
    </label>
  );
}
