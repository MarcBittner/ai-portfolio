import { useEffect, useState } from "react";

type Props = { label: string; value: number; min?: number; max: number; set: (n: number) => Promise<boolean> };

/** Applies on Enter or when the reader leaves the field, so half-typed numbers never reach the plan. */
export function NumberField({ label, value, min = 0, max, set }: Props) {
  const [text, setText] = useState(String(value));
  const [wrong, setWrong] = useState("");
  useEffect(() => setText(String(value)), [value]);
  const apply = async () => {
    const n = Number(text);
    if (text.trim() === "" || !Number.isInteger(n) || n < min || n > max) {
      setWrong(`Whole number, ${min} to ${max.toLocaleString("en-US")}. Still ${value.toLocaleString("en-US")}.`);
      return setText(String(value));
    }
    setWrong("");
    if (n !== value && !(await set(n))) setText(String(value));
  };
  return (
    <label>
      {label}
      <input inputMode="numeric" maxLength={9} value={text} aria-invalid={!!wrong} onChange={(e) => setText(e.target.value)}
        onBlur={apply} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} />
      {wrong && <span className="wrong" role="alert">{wrong}</span>}
    </label>
  );
}

/** A date typed by hand passes through years like 0002, so it too waits until the reader leaves the field. */
export function DateInput({ value, set }: { value: string; set: (day: string) => Promise<boolean> }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  const apply = async () => {
    if (!text) return setText(value);
    if (text !== value && !(await set(text))) setText(value);
  };
  return (
    <input type="date" value={text} required onChange={(e) => setText(e.target.value)} onBlur={apply}
      onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} />
  );
}
