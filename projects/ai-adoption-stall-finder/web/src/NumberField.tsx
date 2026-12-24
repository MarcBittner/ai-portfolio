import { useEffect, useRef, useState } from "react";
import { readNumber } from "./view";

export function NumberField({ label, value, low, high, whole = true, onChange }: {
  label: string; value: number; low: number; high: number; whole?: boolean; onChange: (n: number) => void;
}) {
  const [text, setText] = useState(String(value));
  const timer = useRef<number>();
  const good = readNumber(text, low, high, whole) !== null;
  useEffect(() => () => window.clearTimeout(timer.current), []);
  return (
    <label className="field">
      {label}
      <input inputMode="decimal" value={text} aria-invalid={!good} onChange={(e) => {
        setText(e.target.value);
        window.clearTimeout(timer.current);
        const n = readNumber(e.target.value, low, high, whole);
        if (n !== null) timer.current = window.setTimeout(() => onChange(n), 300);
      }} />
      {!good && <small className="bad">Enter {low} to {high}</small>}
    </label>
  );
}
