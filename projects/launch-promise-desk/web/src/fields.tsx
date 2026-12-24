import { useEffect, useState, type MouseEvent, type ReactNode } from "react";

/** After a list gets shorter, the second half of a double click would land on the next entry. */
export const once = (act: () => void) => (e: MouseEvent) => { if (e.detail < 2) act(); };

export const Field = ({ label, children }: { label: string; children: ReactNode }) => (
  <label className="field"><span>{label}</span>{children}</label>
);

/** Commits only whole, in-range numbers, when the reader leaves the field or presses Enter. */
export function Num({ value, onChange, min = 0, max, label }: { value: number; onChange: (n: number) => void; min?: number; max: number; label: string }) {
  const [draft, setDraft] = useState(String(value));
  useEffect(() => setDraft(String(value)), [value]);
  const commit = () => {
    const n = Math.round(Number(draft));
    const ok = draft.trim() !== "" && Number.isFinite(n) ? Math.min(max, Math.max(min, n)) : value;
    setDraft(String(ok));
    if (ok !== value) onChange(ok);
  };
  return <input type="number" aria-label={label} title={`${min} to ${max}`} min={min} max={max} value={draft} onChange={(e) => setDraft(e.target.value)}
    onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} />;
}

export function DateBox({ value, onChange, label, optional = false }: { value: string | null; onChange: (s: string | null) => void; label: string; optional?: boolean }) {
  const [draft, setDraft] = useState(value ?? "");
  useEffect(() => setDraft(value ?? ""), [value]);
  const commit = () => {
    if (draft === (value ?? "")) return;
    if (draft >= "2000-01-01" && draft <= "2099-12-31") onChange(draft);
    else if (!draft && optional) onChange(null);
    else setDraft(value ?? "");
  };
  return <input type="date" aria-label={label} value={draft} onChange={(e) => setDraft(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} />;
}
