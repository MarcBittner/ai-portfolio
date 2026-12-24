import { useEffect, useState } from "react";

/** Keeps what is being typed, and reports it only once it is a number. */
export function Num({ label, value, set, step = "any", hide = false }:
  { label: string; value: number; set: (n: number) => void; step?: string; hide?: boolean }) {
  const [text, setText] = useState(String(value));
  useEffect(() => { setText((t) => (t !== "" && Number(t) === value ? t : String(value))); }, [value]);
  return (
    <label className={hide ? "num bare" : "num"}>
      <span>{label}</span>
      <input type="number" min="0" step={step} value={text} aria-label={label} onChange={(e) => {
        setText(e.target.value);
        if (e.target.value !== "" && Number.isFinite(Number(e.target.value))) set(Number(e.target.value));
      }} onBlur={() => setText(String(value))} />
    </label>
  );
}
