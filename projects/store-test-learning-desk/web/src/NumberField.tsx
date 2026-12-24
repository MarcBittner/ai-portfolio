import { useEffect, useState } from "react";

type Props = { label: string; value: number; min: number; max: number; unit?: string; prefix?: string; onSave: (n: number) => void };

/** Saves on Enter or when left, so half-typed numbers are never sent. */
export function NumberField({ label, value, min, max, unit, prefix, onSave }: Props) {
  const [text, setText] = useState(String(value));
  const [bad, setBad] = useState(false);
  useEffect(() => { setText(String(value)); setBad(false); }, [value]);
  const save = () => {
    const n = Number(text.replace(/,/g, ""));
    if (!text.trim() || !Number.isFinite(n) || n < min || n > max) { setBad(true); return; }
    setBad(false);
    if (n !== value) onSave(n);
  };
  return (
    <label className="field">
      <span>{label}</span>
      <span className="unit">
        {prefix}
        <input inputMode="decimal" value={text} aria-invalid={bad} onChange={(e) => setText(e.target.value)}
          onBlur={save} onKeyDown={(e) => e.key === "Enter" && save()} />
        {unit}
      </span>
      {bad && <em role="alert">Use {min.toLocaleString("en-US")} to {max.toLocaleString("en-US")}</em>}
    </label>
  );
}
