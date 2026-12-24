import { useEffect, useState } from "react";
import { isDate } from "./dates";

/** Typing a year passes through 0002 and 0020, so only a real date is handed on. */
export function DateField({ value, set }: { value: string; set: (on: string) => void }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  return <input type="date" value={text} onBlur={() => setText(value)}
    onChange={(e) => { setText(e.target.value); if (isDate(e.target.value)) set(e.target.value); }} />;
}

export function NumberField({ value, min, max, label, set }: { value: number; min: number; max: number; label: string; set: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const commit = () => {
    const n = Math.round(Number(text)), ok = text.trim() !== "" && n >= min && n <= max;
    if (ok && n !== value) set(n);
    setText(String(ok ? n : value));
  };
  return <input type="number" aria-label={label} min={min} max={max} value={text} onChange={(e) => setText(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} />;
}
