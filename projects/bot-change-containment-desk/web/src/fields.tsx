import { useEffect, useState } from "react";

/** Saves when the reader leaves the field, so half-typed values never reach the battery. */
export function NumberBox({ label, value, min, max, whole, onSave }: {
  label: string; value: number; min: number; max: number; whole?: boolean; onSave: (v: number) => void;
}) {
  const [text, setText] = useState(String(value));
  const n = Number(text);
  const wrong = text.trim() === "" || !Number.isFinite(n) || n < min || n > max || (whole && !Number.isInteger(n));
  useEffect(() => setText(String(value)), [value]);
  return (
    <label>{label}
      <input inputMode="decimal" value={text} aria-invalid={wrong} onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
        onBlur={() => (wrong ? setText(String(value)) : n !== value && onSave(n))} />
      {wrong && <small className="error">{whole ? "Número entero" : "Número"} de {min} a {max}</small>}
    </label>
  );
}

export function TextBox({ label, value, rows, optional, max = 400, hint, onSave }: {
  label: string; value: string; rows?: number; optional?: boolean; max?: number; hint?: string; onSave: (v: string) => void;
}) {
  const [text, setText] = useState(value);
  const wrong = !optional && !text.trim();
  useEffect(() => setText(value), [value]);
  const props = {
    value: text, maxLength: max, "aria-invalid": wrong,
    onChange: (e: { target: { value: string } }) => setText(e.target.value),
    onBlur: () => (wrong ? setText(value) : text.trim() !== value && onSave(text.trim())),
  };
  return <label>{label}{rows ? <textarea rows={rows} {...props} /> : <input {...props} />}{hint && <small>{hint}</small>}</label>;
}
