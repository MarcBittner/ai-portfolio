import { type ReactNode, useEffect, useState } from "react";
import { DAY_NAMES, type Plan } from "./model";

export const colour = (plan: Plan, promise: string | null): string => {
  const i = plan.promises.findIndex((p) => p.id === promise);
  return i < 0 ? "var(--none)" : `var(--p${i % 6})`;
};
export const Chip = ({ plan, promise }: { plan: Plan; promise: string | null }) =>
  <span className="chip" style={{ background: colour(plan, promise) }} aria-hidden="true" />;

export function Section({ id, title, lead, children }: { id: string; title: string; lead: string; children: ReactNode }) {
  return <section id={id} aria-labelledby={`${id}-h`}><h2 id={`${id}-h`}>{title}</h2><p className="lead">{lead}</p>{children}</section>;
}

/** Keeps what is typed until it is a whole number in range; only then does the plan change. */
export function Num({ label, value, min, max, onChange }: { label: string; value: number; min: number; max: number; onChange: (n: number) => void }) {
  const [typed, setTyped] = useState(String(value));
  useEffect(() => setTyped(String(value)), [value]);
  const n = Number(typed), ok = typed.trim() !== "" && Number.isInteger(n) && n >= min && n <= max;
  return (
    <span className="num">
      <input aria-label={label} aria-invalid={!ok} inputMode="numeric" value={typed}
        onChange={(e) => {
          setTyped(e.target.value);
          const x = Number(e.target.value);
          if (e.target.value.trim() && Number.isInteger(x) && x >= min && x <= max) onChange(x);
        }}
        onBlur={() => { if (!ok) setTyped(String(value)); }} />
      {!ok && <small className="bad">{min} to {max}</small>}
    </span>
  );
}

export function Text({ label, value, onChange }: { label: string; value: string; onChange: (s: string) => void }) {
  const [typed, setTyped] = useState(value);
  useEffect(() => setTyped(value), [value]);
  return <input aria-label={label} aria-invalid={!typed.trim()} value={typed} maxLength={120}
    onChange={(e) => { setTyped(e.target.value); if (e.target.value.trim()) onChange(e.target.value); }}
    onBlur={() => { if (!typed.trim()) setTyped(value); }} />;
}

export function Pick({ label, value, options, onChange }: { label: string; value: string; options: [string, string][]; onChange: (s: string) => void }) {
  return <select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}>
    {options.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
  </select>;
}
export const DAY_OPTIONS = DAY_NAMES.map((d, i): [string, string] => [String(i), d]);
