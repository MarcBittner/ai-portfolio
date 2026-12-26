import { useEffect, useId, useState } from "react";
import type { Route } from "./types";

export const RouteTag = ({ route }: { route: Route | null }) =>
  route ? <span className={`route ${route.toLowerCase()}`}>{route}</span> : <span className="route none">Cannot decide</span>;

interface NumberProps {
  label: string;
  hidden?: boolean;
  value: number | undefined;
  min: number;
  max: number;
  whole?: boolean;
  before?: string;
  after?: string;
  onChange: (n: number) => void;
}

export function NumberField({ label, hidden, value, min, max, whole = true, before, after, onChange }: NumberProps) {
  const id = useId();
  const [text, setText] = useState(value?.toLocaleString("en-US") ?? "");
  const read = (t: string) => (t.trim() ? Number(t.replace(/[,$\s]/g, "")) : NaN);
  useEffect(() => setText((t) => (value === undefined || read(t) === value ? t : value.toLocaleString("en-US"))), [value]);
  const wrong = (n: number) => !Number.isFinite(n) || n < min || n > max || (whole && !Number.isInteger(n));
  const bad = wrong(read(text)) && !(value === undefined && !text);
  return (
    <span className="number">
      <label htmlFor={id} className={hidden ? "sr" : ""}>{label}</label>
      <span className="box">
        {before}
        <input
          id={id}
          inputMode="decimal"
          value={text}
          maxLength={14}
          aria-invalid={bad}
          style={{ width: `calc(${Math.max(value === undefined ? 8 : 2, Math.min(text.length, 14)) + 1}ch + 20px)` }}
          onChange={(e) => {
            setText(e.target.value);
            const n = read(e.target.value);
            if (!wrong(n)) onChange(n);
          }}
          onBlur={() => !bad && value !== undefined && setText(value.toLocaleString("en-US"))}
        />
        {after}
      </span>
      {bad && (
        <span className="bad" role="alert">
          Enter a {whole ? "whole number" : "number"} from {min.toLocaleString("en-US")} to {max.toLocaleString("en-US")}.{value !== undefined && ` Still using ${value.toLocaleString("en-US")}.`}
        </span>
      )}
    </span>
  );
}
