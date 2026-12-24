import { useEffect, useId, useState } from "react";
import { iso, parseDay } from "./calendar";
import type { Day } from "./types";

interface NumberProps {
  label: string;
  value: number;
  min?: number;
  max: number;
  whole?: boolean;
  hideLabel?: boolean;
  onChange: (value: number) => void;
}

/** Commits on Enter or when the field is left, so that a half-typed number never moves the plan. */
export function NumberField({ label, value, min = 0, max, whole = true, hideLabel, onChange }: NumberProps) {
  const [text, setText] = useState(String(value));
  const [error, setError] = useState("");
  const id = useId();
  useEffect(() => {
    setText(String(value));
    setError("");
  }, [value]);
  const commit = () => {
    const n = text.trim() === "" ? NaN : Number(text);
    if (!(n >= min && n <= max) || (whole && !Number.isInteger(n))) {
      setError(`${whole ? "A whole number" : "A number"} from ${min} to ${max.toLocaleString("en-US")}. Still using ${value}.`);
      return;
    }
    setError("");
    if (n !== value) onChange(n);
  };
  return (
    <div className="field">
      <label htmlFor={id} className={hideLabel ? "sr" : ""}>{label}</label>
      <input
        id={id}
        inputMode="decimal"
        value={text}
        aria-invalid={!!error}
        aria-describedby={error ? `${id}e` : undefined}
        onChange={(e) => setText(e.target.value)}
        onBlur={commit}
        onKeyDown={(e) => e.key === "Enter" && commit()}
      />
      {error && <small id={`${id}e`} className="error" role="alert">{error}</small>}
    </div>
  );
}

export function DateField({ label, value, hideLabel, onChange }: { label: string; value: Day; hideLabel?: boolean; onChange: (day: Day) => void }) {
  const [text, setText] = useState(iso(value));
  const id = useId();
  useEffect(() => setText(iso(value)), [value]);
  const commit = () => {
    const day = parseDay(text);
    if (day === null) setText(iso(value));
    else if (day !== value) onChange(day);
  };
  return (
    <div className="field">
      <label htmlFor={id} className={hideLabel ? "sr" : ""}>{label}</label>
      <input id={id} type="date" min="2000-01-01" max="2099-12-31" value={text} onChange={(e) => setText(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} />
    </div>
  );
}

export function DaysOffField({ value, onChange }: { value: Day[]; onChange: (days: Day[]) => void }) {
  const shown = value.map(iso).join(", ");
  const [text, setText] = useState(shown);
  const [error, setError] = useState("");
  const id = useId();
  useEffect(() => {
    setText(shown);
    setError("");
  }, [shown]);
  const commit = () => {
    const words = text.split(/[\s,;]+/).filter(Boolean);
    const days = words.map(parseDay);
    const wrong = words.find((_, i) => days[i] === null);
    if (wrong || words.length > 60) return setError(wrong ? `“${wrong}” is not a date like 2027-02-15. Nothing changed.` : "At most 60 days off. Nothing changed.");
    setError("");
    const next = [...new Set(days as Day[])].sort((a, b) => a - b);
    if (next.join() !== value.join()) onChange(next);
    else setText(shown);
  };
  return (
    <div className="field">
      <label htmlFor={id}>Days nobody works, besides weekends</label>
      <input id={id} value={text} aria-invalid={!!error} onChange={(e) => setText(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} />
      {error && <small className="error" role="alert">{error}</small>}
    </div>
  );
}
