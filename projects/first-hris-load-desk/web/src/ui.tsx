import { useEffect, useState, type ReactNode } from "react";

export function NumberBox({ label, value, min, max, step = 1, unit, onChange, hideLabel }: { label: string; value: number; min: number; max: number; step?: number; unit?: string; onChange: (n: number) => void; hideLabel?: boolean }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const n = Number(text), ok = text.trim() !== "" && Number.isFinite(n) && n >= min && n <= max;
  return (
    <label className="num">
      <span className={hideLabel ? "sr" : ""}>{label}</span>
      <span className="numrow">
        <input type="number" inputMode="decimal" min={min} max={max} step={step} value={text} aria-invalid={!ok}
          onChange={(e) => { setText(e.target.value); const v = Number(e.target.value); if (e.target.value.trim() && Number.isFinite(v) && v >= min && v <= max) onChange(v); }}
          onBlur={() => { if (!ok) setText(String(value)); }} />
        {unit && <span className="muted">{unit}</span>}
      </span>
      {!ok && <span className="bad small">{min} to {max}</span>}
    </label>
  );
}

const MARK = { ready: "✓", can: "○", next: "→", warn: "!" };
export const Tag = ({ kind, children }: { kind: keyof typeof MARK; children: ReactNode }) => <span className={`tag ${kind}`}><span aria-hidden="true">{MARK[kind]} </span>{children}</span>;

export function download(name: string, text: string, type: string) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const and = (xs: string[]) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);
