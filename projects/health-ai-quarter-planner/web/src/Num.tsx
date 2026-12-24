import { useEffect, useState } from "react";

/** A number that is sent on only when the reader leaves the field, so the plan is not redone at every key. */
export function Num({ value, onChange, label, min = 0, max, step = 1, width = 70 }: {
  value: number; onChange: (n: number) => void; label: string; min?: number; max: number; step?: number; width?: number;
}) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const commit = () => {
    const n = Number(text);
    if (text.trim() === "" || !Number.isFinite(n)) return setText(String(value));
    const ok = Math.min(max, Math.max(min, Number.isInteger(step) ? Math.round(n) : n));
    setText(String(ok));
    if (ok !== value) onChange(ok);
  };
  return <input type="number" aria-label={label} value={text} min={min} max={max} step={step} style={{ width }}
    onChange={(e) => setText(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} />;
}
