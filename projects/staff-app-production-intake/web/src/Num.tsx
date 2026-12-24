import { useEffect, useState } from "react";

/** A number field that reports a value only when it is complete and allowed. */
export function Num({ label, value, max, step = 1, min = 0, hide, onChange }:
  { label: string; value: number; max: number; step?: number; min?: number; hide?: boolean; onChange: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const n = Number(text);
  const ok = text.trim() !== "" && Number.isFinite(n) && n >= min && n <= max && (step % 1 !== 0 || Number.isInteger(n));
  const done = () => { if (ok && n !== value) onChange(n); else if (!ok) setText(String(value)); };
  return (
    <label className={hide ? "num bare" : "num"}>
      {!hide && <span>{label}</span>}
      <input type="number" inputMode="decimal" aria-label={label} aria-invalid={!ok} min={min} max={max} step={step} value={text}
        onChange={(e) => setText(e.target.value)} onBlur={done} onKeyDown={(e) => e.key === "Enter" && done()} />
    </label>
  );
}
