import { useEffect, useState } from "react";

export function NumberField(p: { label: string; value: number; min?: number; max?: number; step?: number; hideLabel?: boolean; onChange: (n: number) => void }) {
  const [text, setText] = useState(String(p.value));
  useEffect(() => setText(String(p.value)), [p.value]);
  const min = p.min ?? 0, max = p.max ?? 1_000_000, step = p.step ?? 1;
  const n = Number(text);
  const ok = text.trim() !== "" && Number.isFinite(n) && n >= min && n <= max && (step < 1 || Number.isInteger(n));
  return (
    <label className="field">
      <span className={p.hideLabel ? "sr" : ""}>{p.label}</span>
      <input
        type="number" value={text} min={min} max={max} step={step} aria-invalid={!ok}
        onChange={(e) => {
          setText(e.target.value);
          const v = Number(e.target.value);
          if (e.target.value.trim() !== "" && v >= min && v <= max && (step < 1 || Number.isInteger(v))) p.onChange(v);
        }}
        onBlur={() => { if (!ok) setText(String(p.value)); }}
      />
      {!ok && <em>{min} to {max}</em>}
    </label>
  );
}

export function download(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
