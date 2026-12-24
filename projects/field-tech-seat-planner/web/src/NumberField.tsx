import { useEffect, useId, useState } from "react";
import { readNumber } from "./view";

type Props = { label: string; unit: string; min: number; max: number; step?: number; whole?: boolean; value: number; onValue: (v: number) => void };

export function NumberField({ label, unit, min, max, step = 1, whole, value, onValue }: Props) {
  const id = useId();
  const [text, setText] = useState(String(value));
  useEffect(() => setText((t) => (Number(t) === value && t.trim() !== "" ? t : String(value))), [value]);
  const bad = readNumber(text, min, max, whole) === null;
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <span>
        <input id={id} type="number" min={min} max={max} step={step} value={text} aria-invalid={bad}
          onChange={(e) => {
            setText(e.target.value);
            const v = readNumber(e.target.value, min, max, whole);
            if (v !== null) onValue(v);
          }} />
        <small>{bad ? `${whole ? "whole number, " : ""}${min.toLocaleString("en-US")} to ${max.toLocaleString("en-US")}` : unit}</small>
      </span>
    </div>
  );
}
