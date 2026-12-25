import { useEffect, useState } from "react";
import { readNumber } from "./view";

interface Props { label: string; value: number; min: number; max: number; unit?: string; onChange: (n: number) => void }

export function NumberField({ label, value, min, max, unit, onChange }: Props) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText((t) => (readNumber(t, min, max) === value ? t : String(value))), [value, min, max]);
  const bad = readNumber(text, min, max) === null;
  return (
    <label className="number">
      <span>{label}</span>
      <input inputMode="decimal" value={text} aria-invalid={bad} onChange={(e) => {
        setText(e.target.value);
        const n = readNumber(e.target.value, min, max);
        if (n !== null && n !== value) onChange(n);
      }} />
      {unit && <span>{unit}</span>}
      {bad && <em>a number from {min} to {max}</em>}
    </label>
  );
}
