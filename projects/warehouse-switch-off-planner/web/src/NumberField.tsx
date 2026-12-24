import { useEffect, useState } from "react";
import { num } from "./view";

// Not rounded: leaving a field must not change the number in it.
const exact = (n: number) => n.toLocaleString("en-US", { maximumFractionDigits: 6 });

type Props = { label: string; value: number; min: number; max: number; whole?: boolean; before?: string; after?: string; onSave: (n: number) => void };

/** Saves on Enter or when left, so half-typed numbers are never sent. */
export function NumberField({ label, value, min, max, whole, before, after, onSave }: Props) {
  const [text, setText] = useState(exact(value));
  const [bad, setBad] = useState(false);
  useEffect(() => { setText(exact(value)); setBad(false); }, [value]);
  const save = () => {
    const n = text.trim() ? Number(text.replace(/[\s,$%]/g, "")) : NaN;
    if (!Number.isFinite(n) || n < min || n > max || (whole && !Number.isInteger(n))) { setBad(true); return; }
    setBad(false);
    if (n !== value) onSave(n); else setText(exact(value));
  };
  return (
    <label className="field"><span>{label}</span>
      <span className="unit">{before}<input inputMode="decimal" value={text} aria-invalid={bad} onChange={(e) => setText(e.target.value)} onBlur={save}
        onKeyDown={(e) => e.key === "Enter" && save()} />{after}</span>
      {bad && <em role="alert">{whole ? "A whole number" : "A number"} from {num(min)} to {num(max)}</em>}
    </label>
  );
}

export function DateField({ label, value, onSave }: { label: string; value: string; onSave: (d: string) => void }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  const good = text >= "2020-01-01" && text <= "2060-01-01";
  const save = () => { if (good && text !== value) onSave(text); };
  return (
    <label className="field"><span>{label}</span>
      <input type="date" value={text} min="2020-01-01" max="2060-01-01" aria-invalid={!good} onChange={(e) => setText(e.target.value)} onBlur={save}
        onKeyDown={(e) => e.key === "Enter" && save()} />
      {!good && <em role="alert">A date from 2020 to 2060</em>}
    </label>
  );
}
