import { useEffect, useState } from "react";

interface Props {
  label: string;
  unit?: string;
  value: number;
  min: number;
  max: number;
  whole?: boolean;
  onChange: (n: number) => void;
}

export function NumberField({ label, unit, value, min, max, whole, onChange }: Props) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const n = Number(text);
  const ok = text.trim() !== "" && n >= min && n <= max && (!whole || Number.isInteger(n));
  const commit = () => ok && n !== value && onChange(n);
  return (
    <label className="field">
      {label}{" "}
      <span>
        <input inputMode="decimal" value={text} aria-invalid={!ok} onChange={(e) => setText(e.target.value)}
          onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} />{unit ? ` ${unit}` : ""}
      </span>
      {!ok && <em className="bad">{min} to {max}{whole ? ", whole" : ""}</em>}
    </label>
  );
}
