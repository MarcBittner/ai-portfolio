import { useEffect, useState } from "react";

interface Props<T> { label: string; value: T; set: (v: T) => boolean | void; hideLabel?: boolean }

/** Holds what is typed until it is a value the plan accepts, so half a number never reaches the plan. */
export function NumberField({ label, value, set, min, max, hideLabel }: Props<number> & { min: number; max: number }) {
  const [text, setText] = useState(String(value));
  const [wrong, setWrong] = useState(false);
  useEffect(() => { setText(String(value)); setWrong(false); }, [value]);
  const take = (raw: string) => {
    setText(raw);
    const n = Number(raw);
    const ok = raw.trim() !== "" && Number.isFinite(n) && n >= min && n <= max;
    setWrong(!ok);
    if (ok && n !== value) set(n);
  };
  return (
    <label className="field">
      <span className={hideLabel ? "hidden" : ""}>{label}</span>
      <input inputMode="decimal" size={6} value={text} aria-invalid={wrong} onChange={(e) => take(e.target.value)}
        onBlur={() => { setText(String(value)); setWrong(false); }} />
      {wrong && <em role="alert">{min} to {max}</em>}
    </label>
  );
}

export function DateField({ label, value, set }: Props<string>) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  // A date is taken on leaving the field: while it is typed, the browser reports half-finished years.
  return (
    <label className="field">
      <span>{label}</span>
      <input type="date" value={text} onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
        onBlur={() => { if (!text || (text !== value && set(text) === false)) setText(value); }} />
    </label>
  );
}
