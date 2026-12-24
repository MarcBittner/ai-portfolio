import { useEffect, useState } from "react";

interface Props {
  label: string;
  unit?: string;
  value: number;
  min: number;
  max: number;
  whole?: boolean;
  onChange: (n: number) => void;
}

export function NumberField({ label, unit, value, min, max, whole, onChange }: Props) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText((t) => (Number(t) === value ? t : String(value))), [value]);
  const valid = (v: string) => v.trim() !== "" && Number(v) >= min && Number(v) <= max && (!whole || Number.isInteger(Number(v)));
  const ok = valid(text);
  const type = (v: string) => {
    setText(v);
    // The advice follows each valid keystroke, so a button never acts on a number the reader has not seen applied.
    if (valid(v) && Number(v) !== value) onChange(Number(v));
  };
  return (
    <label className="field">
      {label}{" "}
      <span>
        <input inputMode="decimal" value={text} aria-invalid={!ok} onChange={(e) => type(e.target.value)} />{unit ? ` ${unit}` : ""}
      </span>
      {!ok && <em className="bad">Not used. Enter {whole ? "a whole number " : ""}{min} to {max}</em>}
    </label>
  );
}
