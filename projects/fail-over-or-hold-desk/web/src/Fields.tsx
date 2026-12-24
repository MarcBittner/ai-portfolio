import { useEffect, useState } from "react";
import { parseNumber } from "./view";

export function NumberField(p: {
  label: string; value: number | null; min: number; max: number; unit?: string; decimals?: boolean; optional?: boolean;
  hideLabel?: boolean; onChange: (n: number | null) => void;
}) {
  const [text, setText] = useState(String(p.value ?? ""));
  useEffect(() => {
    if (parseNumber(text, p.min, p.max, !p.decimals) !== p.value) setText(String(p.value ?? ""));
  }, [p.value]);
  const [refused, setRefused] = useState(false);
  const empty = p.optional && !text.trim();
  const bad = !empty && parseNumber(text, p.min, p.max, !p.decimals) === null;
  return (
    <label className="field">
      <span className={p.hideLabel ? "sr" : ""}>{p.label}</span>
      <span className="with-unit">
        <input inputMode="decimal" value={text} aria-invalid={bad} placeholder={p.optional ? "no limit" : ""}
          onChange={(e) => {
            setText(e.target.value);
            setRefused(false);
            const n = parseNumber(e.target.value, p.min, p.max, !p.decimals);
            if (n !== null && n !== p.value) p.onChange(n);
            else if (p.optional && !e.target.value.trim()) p.onChange(null);
          }}
          onBlur={() => { if (bad) { setText(String(p.value ?? "")); setRefused(true); } }} />
        {p.unit && <small>{p.unit}</small>}
      </span>
      {(bad || refused) && <em role="alert">{p.min.toLocaleString("en-US")} to {p.max.toLocaleString("en-US")}{p.decimals ? "" : ", whole number"}</em>}
    </label>
  );
}

export function TextField(p: { label: string; value: string; hideLabel?: boolean; onChange: (s: string) => void }) {
  return (
    <label className="field">
      <span className={p.hideLabel ? "sr" : ""}>{p.label}</span>
      <input maxLength={80} value={p.value} aria-invalid={!p.value.trim()} onChange={(e) => p.onChange(e.target.value)} />
    </label>
  );
}
