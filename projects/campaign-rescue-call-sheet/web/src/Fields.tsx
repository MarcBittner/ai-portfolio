import { useState } from "react";
import { isDate } from "./dates";

interface NumberProps { label: string; value: number; onChange: (n: number) => void; min?: number; max?: number; whole?: boolean; bare?: boolean; unit?: string }

/** Keeps what is typed until it is a usable number, so a half-typed value never reaches the plan. */
export function NumberField({ label, value, onChange, min = 0, max = 1e9, whole, bare, unit }: NumberProps) {
  const [draft, setDraft] = useState<string | null>(null);
  const problem = (s: string) => {
    const n = Number(s);
    if (s.trim() === "" || !Number.isFinite(n)) return "Enter a number";
    if (n < min) return `At least ${min}`;
    if (n > max) return `At most ${max.toLocaleString("en-US")}`;
    return whole && !Number.isInteger(n) ? "Whole numbers only" : "";
  };
  const error = draft === null ? "" : problem(draft);
  const input = (
    <input
      inputMode="decimal" aria-label={bare ? label : undefined} aria-invalid={!!error} title={error || undefined}
      value={draft ?? String(value)}
      onChange={(e) => {
        const s = e.target.value.replace(/[$,]/g, "");
        setDraft(s);
        if (!problem(s)) onChange(Number(s));
      }}
      onBlur={() => setDraft(null)}
    />
  );
  if (bare) return <>{input}{error && <em role="alert">{error}</em>}</>;
  return <label className="field"><span>{label}{unit && <small> {unit}</small>}</span>{input}{error && <em role="alert">{error}</em>}</label>;
}

/** Keeps a half-typed date: the year passes through 0002 and 0020 on its way to 2027. */
export function DateField({ label, value, onChange }: { label: string; value: string; onChange: (iso: string) => void }) {
  const [draft, setDraft] = useState<string | null>(null);
  return (
    <label className="field"><span>{label}</span>
      <input type="date" value={draft ?? value} min="2000-01-01" max="2099-12-31"
        onBlur={() => setDraft(null)}
        onChange={(e) => { setDraft(e.target.value); if (isDate(e.target.value) && e.target.value >= "2000" && e.target.value < "2100") onChange(e.target.value); }} />
    </label>
  );
}

export function CopyButton({ text, label }: { text: string; label: string }) {
  const [state, setState] = useState("");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setState("Copied");
    } catch {
      setState("Copy was blocked. Select the text instead");
    }
    setTimeout(() => setState(""), 2500);
  };
  return <button className="quiet" onClick={copy}>{state || label}</button>;
}
