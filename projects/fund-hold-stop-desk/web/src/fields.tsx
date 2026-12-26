import { useEffect, useState } from "react";

const parse = (s: string) => (/^\s*-?[\d,]*\.?\d+\s*$|^\s*-?[\d,]+\.?\s*$/.test(s) ? Number(s.replace(/,/g, "")) : NaN);

/** Applies on Enter or when the field is left, and only when the number is allowed. */
export function NumberField(p: { label: string; value: number; min: number; max: number; whole?: boolean; onChange: (n: number) => void }) {
  const shown = String(Math.round(p.value * 100) / 100);
  const [text, setText] = useState(shown);
  const [fault, setFault] = useState("");
  useEffect(() => { setText(shown); setFault(""); }, [shown]);
  const apply = () => {
    if (text === shown) { setFault(""); return; }
    const n = parse(text);
    if (Number.isNaN(n)) return setFault("Not a number");
    if (n < p.min || n > p.max) return setFault(`From ${p.min.toLocaleString("en-US")} to ${p.max.toLocaleString("en-US")}`);
    if (p.whole && !Number.isInteger(n)) return setFault("A whole number");
    setFault("");
    if (n !== p.value) p.onChange(n);
  };
  return (
    <span className="number">
      <input inputMode="decimal" aria-label={p.label} aria-invalid={fault !== ""} value={text} maxLength={14}
        onChange={(e) => setText(e.target.value)} onBlur={apply} onKeyDown={(e) => { if (e.key === "Enter") apply(); }} />
      {fault && <em role="alert">{fault}</em>}
    </span>
  );
}
